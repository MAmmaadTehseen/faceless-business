# covers.md: first frame and Shorts thumbnails

Scope: the master 25-40 s 2D-animated Short (structure in hooks.md, audio in voice.md). Evidence labels as in hooks.md: **strong** = YouTube/Google primary source, or our own data with n >= 30; **weak** = vendor/creator claims, single cases, our inference. YouTube publishes no CTR for Shorts and no A/B tool, so every design number here that is not a Google spec is weak.

## 1. What is known
- **Two covers, two jobs.** In the swipe feed the Short autoplays and no thumbnail is shown, so frame 0 is the cover. The thumbnail shows only off-feed: search, channel Home/Shorts tabs, home-page Shorts shelf, subscriptions, TV browse. **strong** (Sherman, Creator Insider 2023; YouTube 2024 quote via Social Media Today; YouTube blog 2025-01-28).
- **Feed is most views, but not all.** Hoyos on the YouTube blog: "99.9% of the views are coming from the Shorts feed" (a creator quote, **weak**). Our own Studio read, Escape Velocity 28 days to 2026-11-24: Shorts feed 83.4%, **search 14%** (**strong** for our niche, 3.3K views). Space titles that name a mission get searched ("artemis 14", "starship flight 15"). So for search-shaped Shorts, the thumbnail is worth getting right, not zero.
- **Custom Shorts thumbnails now exist.** YPP creators from 2026-07-24 (YouTube blog). All creators, desktop and mobile, by about 2026-11-24 (Social Media Today; Creator Insider video 2026-11-27). Without an upload, Studio offers 3 suggested frames on desktop or any frame on mobile. **strong** for the YPP date, press for the all-creators date.
- **Spec (Help 72431):** verified account required; 9:16 recommended; 2160x3840 recommended; minimum height 640 px; JPG/PNG; 50 MB on desktop. **strong.**
- **API:** `thumbnails.set` works "including YouTube Shorts", but it should be called "only after the video has finished processing", or "the custom thumbnail might not be applied to the Short". About 50 quota units; 50 MB; jpeg/png. **strong** (Data API reference). Our `youtube.upload()` calls `set_thumbnail` immediately after `videos.insert` (`pipeline/publish/youtube.py:164`), which is exactly the case the docs warn about for Shorts.
- **No native testing.** Test & Compare is not available for Shorts. **strong** (Help 13861714). A cover change can only be judged by before/after traffic-source numbers.
- **Crops.** Every YouTube shelf crop is undocumented. Vendors disagree: some say "full 9:16", some say "closer to 3:2", some say 16:9 on desktop search. **weak.** The Instagram profile grid centre-crops Reels to 3:4 (1080x1440 of a 1080x1920 cover) since early 2025. That is **weak to medium**: reported consistently by several outlets, but I found no Meta primary page.
- **UI overlays.** Google's universal video-ad safe zone for vertical 1080x1920 keeps critical elements out of the top 288 px, left 48 px, right 192 px and bottom 672 px. **strong** (Google PDF), but it covers ad UI, which is heavier than organic Shorts UI. Organic Shorts overlays are, by vendor estimates: top ~160-210 px of icons; right ~120-190 px button column from about y 900 down; bottom ~300-420 px for channel name, title, subscribe and sound. **weak.**
- **Our thumbnail history (long videos):** vague words over a random stock frame gave a CTR of 0.8-2.1%. Subject-first words replaced them on 2026-11-19. Nine of 17 backfills put unrelated stock behind the text, so we switched to branded cards (2026-11-24). This is long-form, not Shorts. The lesson that transfers: the image must be the subject itself, never decoration.

## 2. What the refs do (owner refs, observed)
- In all 8 refs, frame 0 is a mid-action frame of the real scene with the question already set. None opens on a title card, black or a logo (hooks.md section 3).
- 7 of 8 keep the headline pinned for the whole video: the question or law name sits at the top in every frame (c1 to c6, c8). Only c5 swaps its headline per beat. So any frame YouTube might auto-pick still reads as the Short's subject.
- The headline is sentence case, heavy sans, white on dark or black on light, 1-3 lines, top 8-15% of the frame. The only colour words are the two options ("Heater **OFF** or **FULL**?" in blue/orange; c5's "east" in blue).
- Two stacked labelled panels (c1, c2, c4) or two labelled agents (c3, c6) take up the middle 60%. Each one carries a small dark label chip with a live number (TREES 52%, fences painted: 0, ACTUAL: 0 min).
- c2, c4, c7 and c8 burn an Instagram handle or icon into the top-right corner or the end. We drop that: it sits in the right-side UI column, and it is a cross-platform mark.

## 3. Master frame-0 spec (= feed cover), 1080x1920
Zones are y ranges from the top. The "tile-safe" box is the centre 3:4 crop (y 240-1680), so the same frame survives Instagram's grid and any shelf crop between 9:16 and 3:4. animation.md must use these zones.

| zone | y (px) | x (px) | content |
|---|---|---|---|
| top UI margin | 0-200 | — | background only; optional series label chip at y 150-200 (e.g. "BRAESS PARADOX") |
| headline | 288-520 | 72-1008 | the question, 4-9 words, max 2 lines |
| scene | 560-1240 | 48-1032 | two panels (each about 960x320, 40 px gap) or one scene with two agents |
| key labels/numbers | inside scene | 48-888 | option labels plus live number; never in the right 192 px |
| caption band | 1260-1460 | 90-900 | spoken-word captions (talk mode) or one 3-9-word line (watch-only) |
| bottom UI margin | 1460-1920 | — | scene or background only; no text, no numbers |

- **Headline type:** heavy OFL sans already in `assets/fonts/ofl` (default Poppins ExtraBold; final pick in animation.md). Sentence case, 88-104 px, line height 1.1, max 22 characters per line, ending in "?". Colour the 1-2 option words only. Why 88 px minimum: on a desktop shelf tile (about 210 px wide) the frame shrinks to about 0.19x, so 88 px becomes about 17 px, the smallest size that still reads. On a mobile two-column search grid (about 0.5x) it becomes about 44 px. This is arithmetic from typical tile widths, **weak**.
- **Option labels:** 1-3 words each, 40-48 px, bold, white on a solid chip in that option's colour at 85% opacity. The live number sits in the same chip, tabular figures, 44-56 px.
- **Contrast:** text sits on a solid plate or a flat background, never directly on the busy simulation. Text to background >= 7:1 (WCAG AAA; AA is 4.5:1). This is **strong** as a legibility standard and **weak** as a views predictor.
- **Palette (master):** background #0E1420, panels #151E2E with a 2 px #2A3850 border, text #F5F7FA. The two options use colour-blind-safe Okabe-Ito colours: orange #E69F00 and sky blue #56B4E9. Use vermillion #D55E00 for danger or fire, and green #009E73 for "good" only when the colour is not one of the options. Dark base because every ref sim is dark or flat, and so a light subject can pop. **weak.**
- **One dominant contrast:** the eye must find the difference between the two options in one glance (one panel already sparking while the other is calm; one car glowing). There is one focal point, not a dashboard. The Braess ref's slider rows at the bottom are exactly what we cut. **weak** (consistent with the vidIQ and playbook "one subject plus one object" rule, which comes from long-form).
- **Motion state at frame 0:** the sim is already 0.5-1.0 s into its run, rendered as a pre-roll, so frame 0 shows motion trails or a spark and not an empty board. The counters already show non-zero, still-equal-ish values. The answer is never shown.
- **Never on frame 0:** a logo, a channel name, a handle, "Part 1", an emoji, a face or a person, a black or blank panel, the answer, small print below 32 px, or any text in the bottom 460 px or the right 192 px.

## 4. Custom thumbnail (off-feed cover)
Default: upload one custom thumbnail per Short, built from the frame-0 composition, so the feed and the shelf show the same promise.
- **Render:** a Remotion still of the cover composition at **2160x3840** (Help-recommended), JPEG quality 85-90, target under 2 MB (headroom under the 50 MB limit; our long thumbnails already go through the same call).
- **Differences from frame 0**, in this order:
  1. Advance the sim to its most visually divergent moment *before* the turn, for example the top forest half burned while the bottom is untouched, or the traffic jam at its longest. It is a stronger picture and still not the answer.
  2. Drop the caption band; use that space for the scene.
  3. Headline 96-120 px; it may shorten to the 3-5-word core ("Which forest burns?").
  4. Keep everything important inside y 240-1680 (tile-safe).
- **Honesty rule:** the thumbnail shows only states that really happen in the video, with the same numbers. No invented fire, no fake values. This follows the playbook items 13 and 4 (never overstate; title, hook and thumbnail make the same claim). It is also YouTube's misleading-thumbnail policy, which is not specific to Shorts.
- **Language Shorts:** the headline is the search phrase ("Moon in Japanese?"). Under it, the native word sits large in its own script at 160-220 px in that language's channel.json colour, with the romanisation at 64 px. This mirrors the Ten Tongues card that replaced the 0.8%-CTR dark gradient.
- **Upload timing:** call `thumbnails.set` after `videos.list` shows `processingDetails.processingStatus == succeeded` (or on the next sync via the existing `yt_thumbnail_pending_<id>` retry), never straight after `videos.insert`. Budget is 50 units per Short plus 1 unit per status poll. A verified phone is required. All existing channels were verified by 2026-11-19, but a new channel must be verified before its first upload, which is the Escape Velocity lesson.
- **Fallback:** if the upload fails or the account loses verification, the pinned headline (section 2) means any suggested frame still names the subject.

## 5. Variation (inauthentic-content risk)
- The layout grid and palette stay fixed, because that is the channel's identity. The scene, the picture and the headline wording change every time. Never reuse a scene background or the same panel art across two Shorts in a week. Rotate the scene types from animation.md so the grid does not look like a template swap (hooks.md section 1, 2026-10-01 originality update). **weak** (inference from policy wording).

## 6. Pass/fail checks (feed rubric.md)
- PASS: at 0.19x scale (205x365 px) the headline reads and the two options are distinguishable. FAIL: you must squint, or the options look identical.
- PASS: all text lies inside the zones in section 3, with nothing in the right 192 px or bottom 460 px. FAIL: any label, number or caption under the UI.
- PASS: frame 0 shows the question, both labelled options, motion trails and non-zero counters. FAIL: an empty board, a title card, a logo, a handle or black.
- PASS: text contrast >= 7:1 on a solid plate. FAIL: text drawn over the moving sim.
- PASS: the thumbnail is 2160x3840, shows a real pre-turn state with real numbers, keeps the answer hidden, and was set after processing. FAIL: an invented state, the reveal, a 16:9 image, or set at insert time.
- PASS: the headline is pinned through the whole Short, so any auto frame reads. FAIL: frames with no subject text.
- PASS: the colour pair is distinguishable in a deuteranopia simulation. FAIL: a red/green option pair.

## 7. What to measure (Studio, owner reads; no Test & Compare)
- **Traffic source** per Short (feed vs search vs channel pages vs browse). The off-feed share is the only signal the thumbnail can move. Compare 10 Shorts with custom thumbnails against 10 with an auto frame, matched by topic type, before deciding whether the 50 units are worth it.
- **"Viewed vs swiped away"** tests frame 0 (hooks.md section 8). Change one cover variable per batch of 10, for example headline colour words on or off.
- **Instagram:** grid preview crop. Check one posted Reel's grid tile against the 3:4 box once.

## Uncertainties
- No YouTube document gives the crop ratios for Shorts tiles in search, home, subscriptions or TV. The 3:4 tile-safe box is a hedge, not a spec.
- The all-creators date for custom Shorts thumbnails (about 2026-11-24) comes from press and a Creator Insider video, not a Help page I could read in full. Eligibility may still be rolling out by account.
- Organic Shorts UI margins are vendor estimates. Google's numbers are for ads and are deliberately conservative.
- Off-feed share is 14% on one channel (Escape Velocity) and may be lower for non-search topics (behaviour, ideas). Nothing measures thumbnail effect on Shorts, so the custom thumbnail is a cheap bet, not a proven lever.
- The minimum font size comes from assumed tile widths, not YouTube specs.
- The palette and dark base are taste and ref-matching, not tested.

Sources: [YouTube Help: custom thumbnails](https://support.google.com/youtube/answer/72431?hl=en) · [YouTube Help: Test & compare](https://support.google.com/youtube/answer/13861714) · [YouTube blog: making thumbnails easier, 2026-07-24](https://blog.youtube/news-and-events/making-thumbnails-easier-on-youtube/) · [YouTube blog: Shorts deep dive, 2025-01-28](https://blog.youtube/creator-and-artist-stories/youtube-shorts-deep-dive/) · [YouTube Data API: thumbnails.set](https://developers.google.com/youtube/v3/docs/thumbnails/set) · [Google: universal video ad safe zones (PDF)](https://services.google.com/fh/files/misc/universalsafezones-youtube.pdf) · [Social Media Today: custom Shorts thumbnails for all, 2026-11-24](https://www.socialmediatoday.com/news/youtube-enables-custom-shorts-thumbnails/875687/) · [Creator Insider: custom Shorts thumbnails on mobile](https://www.youtube.com/shorts/cF8fJ1AGdA0) · [PPC Land: Shorts thumbnails, no A/B](https://ppc.land/youtube-ends-2-year-wait-for-shorts-thumbnails-but-blocks-a-b-testing/) · [TechCrunch: Sherman Q&A, 2023](https://techcrunch.com/2023/08/25/youtube-demystifies-the-shorts-algorithm-views-and-answers-other-creator-questions/) · [vidIQ: Shorts thumbnails](https://vidiq.com/blog/post/youtube-shorts-custom-thumbnails/) · [vidIQ: thumbnail tips](https://vidiq.com/blog/post/youtube-thumbnail-tips/) · [Kapwing: Shorts safe zones](https://www.kapwing.com/video-editor/youtube-shorts/safe-zone) · [Kapwing: Instagram 3:4 grid](https://www.kapwing.com/resources/instagrams-new-grid-layout-size-and-dimensions-2025/) · [Buffer: Instagram grid](https://buffer.com/resources/instagram-grid/) · docs/growth-log.md (2026-11-19 thumbnail audit, 2026-11-24 EV Studio read) · docs/research/ai-labs-playbook.md (items 3, 4, 13) · channels/tentongues/channel.json · lab/refs/

COMPLETE
