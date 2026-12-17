# Growth log

Standing loop: measure, diagnose, change, wait 1-3 days, measure again. Snapshot command (read-only):

```
PYTHONPATH=. .venv/bin/python scripts/growth_snapshot.py --days 30
```

Owner target (stated 2026-11-16): 10,000 views per day per video. Milestones on the way, in order:
1. Shorts retention above 70 percent (median today 36-58) so the platforms push past the first test pool.
2. A Short that keeps gaining views after day 2 (today every Short flattens within 48 hours).
3. Median Short above 1,000 views, then one Short past 10,000 total.
4. Daily views per video in the thousands, which on every comparable channel took months of 70 percent-plus retention, not weeks.

## Round 1: 2026-11-16

### Snapshot (last 30 days, public only)

| platform | channel | kind | n | median views | views/day median | median retention % | median AVD s | zero-view | comments |
|---|---|---|---|---|---|---|---|---|---|
| youtube | escapevelocity | long | 8 | 7.5 | 0.9 | 11 | 104 | 0 | 0 |
| youtube | escapevelocity | short | 25 | 24 | 5.0 | 36 | 27 | 0 | 0 |
| youtube | futurework | long | 11 | 7 | 0.7 | 16 | 80 | 1 | 4 |
| youtube | futurework | short | 24 | 14.5 | 1.8 | 40 | 20 | 1 | 0 |
| youtube | tradewinds | long | 8 | 2.5 | 0.2 | 27 | 112 | 3 | 0 |
| youtube | tradewinds | short | 26 | 47 | 8.2 | 58 | 35 | 0 | 0 |
| youtube | tentongues | all | 10 | 0 | 0 | n/a | n/a | 10 | 0 (day one) |
| instagram | escapevelocity | reel | 33 | 126 | | | | 0 | 0 |
| instagram | futurework | reel | 22 | 19.5 | | | | 0 | 0 |
| instagram | tradewinds | reel | 31 | 5 | | | | 2 | 0 |
| facebook | all | reel | 87 | 0 | | | | 85 | 0 |
| hub | all | pageviews | 48 views, 13 uniques, 40 from Pakistan (owner) | | | | | | |

Best Short: 620 views (escapevelocity, "The rescue didn't doom Swift"), retention 29 percent. Its view curve: 5 on day 0, 163 on day 1, 168 from day 2 onward for two weeks. Every Short follows that shape.
Shorts run 42-61 s (median 55); average view duration 20-35 s. Long videos run about 9 minutes with 80-110 s watched.
Posting times: Shorts go out at 13/15/18 UTC by channel; Reels went out in bursts of four within two minutes whenever a long video finished.

Comparison: a new faceless explainer channel typically sees 100-1,000 views per Short in the first test pool and single-digit views on long videos until Shorts bring subscribers. Our test pools are 100-600 impressions (visible as the day-1 jump), which is normal. What is not normal is that none of them get a second wave.

### Diagnosis (where the lag is)

- YouTube Shorts: impressions exist (the day-1 jump), so this is not zero distribution. Retention of 36-58 percent on 55-second Shorts is below the roughly 70 percent that earns a second wave, so each Short dies after its first pool. Zero comments on every upload confirms no engagement signal either.
- YouTube long: effectively no impressions (2-8 views). Expected at this age; longs grow from subscribers that Shorts bring. Retention 11-27 percent is weak but not the bottleneck yet.
- Instagram: escapevelocity reaches the normal non-follower test pool (median 126). futurework (19) and tradewinds (5) do not. Two likely causes: four Reels posted in two minutes (the second to fourth in each burst get 1-6 views on tradewinds) and captions that were the YouTube title plus a non-clickable YouTube link and `#shorts`, with no niche hashtags and no question.
- Facebook: unmeasured, not necessarily zero. The Page token lacks `read_insights`, the Reels `views` field returns 0, and the API refuses `video_insights`. Fix is owner-side (permission) plus the code change below.
- Hub: no organic traffic; the YouTube description links to articles are switched off (`yt_description_links_enabled` is unset).
- Ten Tongues: day one, nothing to judge.

### Hypotheses ranked (impact x cheapness)

1. Shorter Shorts with the payoff before 30 s lift retention to 70 percent and earn a second distribution wave. High impact, cheap (prompt change).
2. Spacing Reels one per day in step with the YouTube slot stops the burst penalty on IG/FB. High impact on IG for futurework/tradewinds, cheap (publisher change, no new infrastructure).
3. Captions with a hook line, a one-comment question and 3-5 niche hashtags raise comments and tell Instagram the niche. Medium impact, cheap.
4. YouTube Short descriptions with keywords, three hashtags and tags (child Shorts were uploaded with an empty description stub and no tags until publish time). Medium impact on search and suggested, cheap.
5. Facebook play counts via `video_insights` once the owner adds `read_insights`. Measurement only, cheap.
6. Hub article links in YouTube descriptions and playlists (settings already built, off). Owner toggle.
7. On-screen hook text card in the first second of each Short (render change). Medium impact, not done this round: touches render/QA and the running bank jobs.
8. Thumbnail and long-title work. Low impact until long videos get impressions; left for a later round.
9. Posting-time tuning. Not enough signal yet; IG by-hour numbers are noise at this volume.

### Shipped in round 1 (commit on main, 2026-11-16)

- Shorts scripts: 75-110 words (about 35-45 s) instead of 110-150; first sentence under twelve words naming an actor, object or number; payoff by sentence three; last line a one-comment question or a loop back to the hook. Applied to child Shorts (`pipeline/script.py`), daily Shorts (`pipeline/shorts_daily.py`, target 80-115, validation widened to 70-160 so saved responses still resume) and `persona/formulas.md`. Each channel's style.md keeps its own voice; only the length line changed.
- New `pipeline/publish/captions.py` (no model calls): Reels caption = spoken hook line, payoff sentence, closing question (script's own or `caption_question` from channel.json), "Full story on our YouTube channel" line, niche `hashtags` from channel.json. No links, no `#shorts`, no `@` (cross-mentions still added by the existing helper). YouTube Short description = hook, payoff, full-video link, channel footer, three niche hashtags plus `#Shorts`. Short tags = own tags, parent tags, then channel niche keywords, up to 15.
- `publish_short`: child Shorts no longer post Reels at production time when their YouTube copy is scheduled for the future. The existing `follow_youtube_to_reels` step in sync publishes them when YouTube makes the Short public, so Reels go out one per day per channel. Gated by shared setting `reels_follow_youtube` (default true). Standalone daily Shorts, Ten Tongues and Shorts without a scheduled YouTube row behave as before.
- `fb_insights`: tries `video_insights` Reel play metrics and keeps the larger of that and the object field; logs the missing-permission message once per video so the owner sees it.
- `scripts/growth_snapshot.py`: the measurement above, rerunnable.
- Tests: `tests/test_captions.py` (8 tests). Full suite: 388 passed.
- Added later the same day: `tighten_shorts` in `pipeline/script.py`. The word budget was prompt-only and the model has overshot before (today's bank run, written on the old prompt, produced 119-126-word Shorts). Every child Short now logs its word count, and any over 110 words gets one small `short_tighten` call (glm-5.3-flash on LunaRoute, effort low, 1500 max tokens) that cuts it to 75-110 words while keeping the hook, the facts and the closing question. A rewrite outside 60-115 words or a failed call keeps the original; resumed saved scripts are never re-paid. Tests: `tests/test_tighten_shorts.py` (4). Suite: 398 passed.

Not touched: bank/stockpile workflow, render, common.py, workflows. Already banked bundles keep their 110-150-word Shorts; new bank runs produce the shorter format.

### What should move, and by when (judge in round 2, on or after 2026-11-19; better 2026-11-23)

| metric | now | expect by round 2 | means |
|---|---|---|---|
| Shorts median retention (YouTube `ctr` column) on Shorts produced after 2026-11-16 | 36-58 % | 65 %+ | hook/length change works |
| Shorts still gaining views on day 3+ | none | at least one per channel | second wave earned |
| Instagram median views, futurework and tradewinds | 19 / 5 | 60+ | spacing + captions work |
| Instagram comments | 0 | any | question line works |
| Facebook plays (now measured) | 2 total across 85 Reels | any movement | Page needs followers first; low priority |
| YouTube Short comments | 0 | a few | closing question works |

Only Shorts whose content id date is after 2026-11-16 count; older queued Shorts (57 scheduled) carry the old scripts and only get the new descriptions when uploaded by the drain.

### Done by the agent on 2026-11-16 (no owner login needed)

- Facebook measured for real: `read_insights` added to the Meta app's Pages use case, new user token generated (owner clicked the consent popup), long-lived Page tokens exchanged and written to `.env` for all four Pages. Result: 85 Reels across the three Pages have 2 plays in total (1 futurework, 1 tradewinds, 0 escapevelocity). Facebook delivers nothing to Pages with no followers; the Reels there are free but worthless until the Pages have an audience. Keep posting (no cost) but judge growth on YouTube and Instagram only.

- `yt_description_links_enabled` and `cross_mentions_enabled` set to `true` in settings; hub links go into new YouTube descriptions and sister-account mentions switch on after three unmentioned Reels per account.
- `instagram_handle` filled for all three explainer channels from the API (`futurework.explained`, `tradewindsreport`, `escapevelocitydaily`).

- Community posts published 2026-11-16 on all four channels from the browser, each with the latest long video's closing question and link (Future Work: buyout list; Trade Winds: tariff ruling prices; Escape Velocity: asteroid suspects; Ten Tongues: bread). Repeat per long video.
- Comments: the only two in the database are the owner's own test comments, already answered. Nothing to reply to yet.
- Instagram Stories cannot be created from the desktop web app, so Reel-to-Story shares stay a phone task.

### Facebook and hub push (2026-11-16, owner asked for a hard effort on both)

Facts first: the four Pages have 0 followers each and no website link; the hub has 25 published articles, Search Console shows 2 indexed and 24 "Discovered, currently not indexed" (sitemap submitted 2026-10-30, last read 2026-11-15, 31 URLs), 1 search click in 30 days.

- Shipped: `pipeline/publish/hub_share.py`. Every published hub article becomes a Facebook Page link post on its channel's Page: new articles right after saving (produce and banked release), older ones backfilled by sync one per Page per UTC day, newest first. Message = title, the article's quick answer (two sentences), the channel's comment question, the link, two niche hashtags. No model calls, idempotent via `fb_article_post_<id>` settings, gated by `fb_article_posts_enabled` (default true). First three posts went out by hand on 2026-11-16 (one per explainer Page). Tests: `tests/test_hub_share.py` (4).
- Done in the browser: requested Google indexing for 8 articles (layoffs, China Busan deal, October jobs report, NASA astronauts, asteroid 1998 KY26, Suez, Kenya rare earths, AI chips seized). Google stopped accepting after that, which matches its daily quota. 16 remain; repeat on later days ("index more").
- Tried and blocked: setting each Page's website to its hub channel page needs `pages_manage_metadata` (API) and the facebook.com About view in the pane has no edit control; Bing Webmaster Tools needs a Google sign-in and OAuth consent that I will not do on the owner's behalf.
- Expectation: Facebook Pages with zero followers will not grow from posts alone. The link posts give the Pages a feed that is not just Reels and give the hub its first inbound links, but follower count is the gate, and the only free lever for that is the owner inviting their own friends from each Page. Hub: indexing requests usually land within days; judge by indexed count and search clicks in round 2, not by views.

### Owner-only levers (one line each)

- Facebook: on each of the three explainer Pages, "Invite friends" from your personal profile (196 followers there). This is the one action that gives the Pages a starting audience; nothing in the pipeline can.
- Facebook: add `pages_manage_metadata` to the app's Pages use case and regenerate the token the same way as `read_insights`, or set Website = https://hub.ammaad.online/c/<channel> by hand in each Page's details.
- Bing Webmaster Tools: sign in with the Google account, "Import from Google Search Console", accept. One minute, and it also covers DuckDuckGo.

- Run the `gh secret set` block from the 2026-11-16 chat so GitHub Actions uses the new Facebook tokens (the agent's secret write was blocked by the permission classifier).
- Ten Tongues phone verified 2026-11-16 (custom thumbnails now allowed).
- Reply to every comment by hand for the first weeks and pin one: the engage job drafts replies but early comment velocity is a ranking signal the owner can supply faster than a 6-hourly cron.
- Instagram: post one Story per Reel (all three accounts are already creator accounts, verified via the API 2026-11-16): the app surfaces Reels to followers through Stories, which the API cannot do.
- YouTube Community posts: the agent can post them from the browser pane each round; ask for it with "community posts".
- Subscribe the three channels to each other and like each other's Shorts from the owner account once; a single early engagement helps the test pool on a brand-new channel.
- Consider hub articles as the Shorts "link in bio" on Instagram (one link per profile): set each profile's link to `https://hub.ammaad.online/c/<channel>`.

### Carry forward to round 2

- Round 2 check: grep bank/produce logs for `short ... words` and `tightened` lines to see how often the model overshoots and whether tightened Shorts hold retention as well as natively short ones.

- If retention moves but views do not, the next lever is the on-screen hook card (render) and a trimmed first 2 s of footage.
- If Instagram tradewinds stays under 20 median with spaced posting, inspect the account itself (shadow restrictions, missing professional category) rather than captions.
- Ten Tongues: judge after seven episodes; its Shorts are 10 per day on one channel, which is a different test from the explainer channels.


## Round 2: 2026-11-17

### Snapshot (last 30 days, public only; round 1 in brackets)

| platform | channel | kind | n | median views | views/day | retention % | zero-view |
|---|---|---|---|---|---|---|---|
| youtube | escapevelocity | short | 25 | 28 (26) | 3.4 | 36 | 0 |
| youtube | tradewinds | short | 27 | 45 (41) | 7.0 | 58 | 1 |
| youtube | futurework | short | 25 | 15 (15) | 1.5 | 39 | 2 |
| youtube | all | long | 28 | 2-7 | 0.2-1.0 | 11-27 | 4 |
| instagram | escapevelocity | short | 33 | 126 (126) | 9.9 | | 0 |
| instagram | tentongues | short | 9 | 107 | 107 | | 0 |
| instagram | futurework | short | 23 | 19 (19.5) | 1.5 | | 0 |
| instagram | tradewinds | short | 32 | 6 (5) | 0.8 | | 3 |
| facebook | all | short | 98 | 0 | 0 | | 96 |
| hub | | | | 71 views, 34 uniques (48 / ~20) | | | US 22 (was ~8) |

Nothing material moved in one day, as expected. Hub uniques and US visits roughly doubled after the Facebook link posts and indexing requests; six Facebook link posts (three by hand, three by sync's backfill) show 0 clicks so far.

### Diagnosis: why round-1 changes cannot show yet

- Every explainer channel had one YouTube upload per day scheduled through 2026-12-09, all produced before round 1. The scheduler placed four child Shorts on four consecutive days per long video while each channel makes three longs a week, so the backlog grew by five days every week. The shorter hook-first Shorts (now consistently 82-110 words in bank runs) would not have reached the public until December.
- Bank mode (until 2026-11-24) banks everything new; `banked_release_per_day` is unset, so releases only add to the end of that queue.
- A regression from round 1: child Reels now wait for the YouTube slot, and sync's follow-up then ran on a fresh runner without the mp4 (`No such file or directory` in sync 44033158218 for old Shorts with no `media_url`). It also tried to post Reels for Shorts that went public weeks ago.
- The YouTube quota ran out at 11:50 UTC today. Correction after the fact: the parent session's `scripts/remove_ai_label.py` made 107 `videos.update` calls (about 5,350 units) at that time to clear the synthetic-media label, and they are in the 7,380 logged. Playlists are not the cause. The remaining 80 videos (about 4,000 units) are cleared after the 08:00 UTC reset on 2026-11-18, so schedule compression is capped per sync run (`compress_schedule_max_per_run`, default 20 updates = 1,020 units) and both fit in one day. Normal days should settle around 2-3k units.

### Shipped in round 2

- Scheduler: the three explainer channels now use `shorts_same_day: true`, `shorts_spacing_hours: 4`, `max_youtube_per_day: 3` in channel.json. Child Shorts fill the parent's day (long plus two Shorts, then the next day at the Shorts hour), never spilling past midnight. Ten Tongues unchanged.
- `pipeline/publish/reschedule.py` + `scripts/compress_schedule.py`: re-slots every future, non-public YouTube publication of a channel under the new calendar in its original order and pushes the new `publishAt` to YouTube (51 units each) and the database. Dry run today: futurework 18 uploads, last slot 2026-12-02 -> 2026-11-22; tradewinds 21, 2026-12-03 -> 2026-11-23; escapevelocity 26, 2026-12-09 -> 2026-11-28. The apply hit Google's quota wall at the first update, so sync now runs `compress()` every six hours (setting `compress_schedule_enabled`, default true) and stops cleanly on quota errors; the backlog moves as quota allows, starting after the 08:00 UTC reset.
- Reels follow-up: restores media through the existing retry/queue paths, skips Shorts with no media on the runner instead of raising, and only follows Shorts whose YouTube copy went public in the last 7 days.
- Tests: `tests/test_reschedule.py` (2), same-day scheduler test, Reels follow-up regression test. Suite: 410 passed.

### What should move by round 3 (2026-11-21 or later)

| metric | now | expect |
|---|---|---|
| explainer uploads going public per channel per day | 1 | 2-3 within a week (watch `compressed schedule` lines in sync logs) |
| days until the hook-first Shorts are public | ~20 | 5-9 |
| Reels follow-up errors in sync | several per run | 0 |
| Facebook link-post clicks (6 posts) | 0 | still ~0 until Pages have followers |
| hub uniques / 30 days | 34 | 60+ once 24 articles are indexed |

### Carry forward / owner

- Sign in to Google in the browser pane again (it came back signed out) so I can request indexing for the remaining 16 articles, 8 a day.
- Decide whether to release banked bundles before 2026-11-24 (`banked_release_per_day` = 1 per channel) now that the calendar can absorb 2-3 uploads a day.


## Round 2b: hooks and SEO research, 2026-11-17 (owner: "are you even trying")

### What our own 72 public Shorts say

| retention bucket | n | median views |
|---|---|---|
| under 35% | 26 | 16.5 |
| 35-50% | 16 | 16.5 |
| 50-70% | 17 | 52 |
| over 70% | 13 | 69 |

Retention is the only trait that correlates with views (r = 0.18; words, title length, numbers and questions in titles are all near zero). Every top-ten Short names a concrete thing in its first sentence (Swift, Starship, Artemis, a $20 billion bill, a 342 percent freight rise). Every bottom-ten Short opens on an abstraction (a Dutch budget, "here's an unpopular take", "your old job might come back", a door latch). Long videos: titles are clever, not searchable ("The Catch Isn't the Real Test"), so they get 2-8 views with no search entry.

### What the research says (vendor blogs, no official YouTube numbers; treat thresholds as rough)

- Shorts: distribution is a staged test; the first filter is swipe-away in the first 2-3 seconds, the second is completion (65% for under-30 s, 50% for 30-60 s). Faceless Shorts autoplay muted, so the first frame must state the topic in text. Loops add replays. Sources: [ContentMatch](https://contentmatch.io/youtube-shorts-algorithm-viewed-vs-swiped-ratio-2026/), [virvid](https://virvid.ai/blog/first-3-seconds-hook-faceless-shorts-2026), [1of10](https://1of10.com/blog/youtube-shorts-analytics/), [socialync](https://www.socialync.io/blog/youtube-shorts-algorithm-2026), [vidIQ hooks](https://vidiq.com/blog/post/viral-video-hooks-youtube-shorts/).
- Long-form SEO: keyword in the first 40 characters of the title, keyword in the first sentence of the description, chapter labels as search phrases, tags nearly irrelevant. Sources: [vidIQ](https://vidiq.com/blog/post/youtube-seo/), [outlierkit](https://outlierkit.com/resources/youtube-seo/).
- Instagram: Trial Reels are the non-follower lever (needs a professional account with enough followers; not exposed in the Instagram Login API), keyword in the first 125 caption characters, said aloud and shown on screen; cover frame matters. Sources: [Hootsuite](https://blog.hootsuite.com/instagram-reels/), [brandID](https://brandid.app/blog/instagram-trial-reels/), [Toptal](https://www.toptal.com/creator/post/instagram-seo).
- Facebook: single-digit Reel views on a Page usually means a "not recommended" flag (check Meta Business Suite > Account status), links in captions, or a cold-start Page with no engagement history. Sources: [lilachbullock](https://www.lilachbullock.com/facebook-reels-not-getting-views/), [advertiserreview](https://advertiserreview.com/social-media/facebook/reels-not-showing/).

### Shipped

- Hook card: every explainer Short now opens with its hook title burned in as a bold boxed headline in the upper third for the first 2.5 s (`pipeline/render.py`, `hook_text`), clear of the action rail and the centred captions; one drawtext per line because ffmpeg 8 draws newlines as missing glyphs. The same frame is the Instagram cover (thumb offset 2 s) and the Facebook Reel cover. Verified on real frames.
- Prompts: `hook_title` under 45 characters naming the subject (proper noun or number) in its first three words; long-video title starts with the searchable subject inside 40 characters, then the angle; description's first sentence states the subject plainly; chapter labels are search phrases. Ideation now prefers topics with a nameable actor plus a hard number, because that is what the top ten have and the bottom ten lack.
- Reels captions already lead with the spoken hook line, carry no links and use niche hashtags (round 1); Facebook Reels get the same caption.

### Not possible from here (owner)

- Instagram Trial Reels: toggle "Trial" when posting from the app; the API we use has no such flag. Run two or three a week per account.
- Facebook: open Meta Business Suite > Account status for each Page and tell me if any says "not recommended"; and invite friends to the Pages. Zero followers plus no engagement history is a cold start nothing automated can fix.
- YouTube Studio: for the next Shorts, read "Viewed vs swiped away" and "Stayed to watch"; I cannot read those through the API.

### Expect

Hook card plus named-subject rules target the 2-second swipe and the 50% retention line. If the next 20 Shorts median above 50% retention, median views should move from the teens to 50+ per the table above, before any algorithmic expansion. 10k a day per video needs the expansion stage; that is a retention problem first, and this is the first round that attacks the muted first frame directly.


## Round 3 check-in: 2026-11-18

Owner: no difference in analytics. Correct, and expected: nothing shipped on 2026-11-16/17 had reached a public video yet. Nine videos went public since 2026-11-17, all rendered and uploaded before round 1 (views 0-95; the 95 is Escape Velocity's "Starlink Dies in Five Years, On Purpose", the one title with a hard named subject). Already-uploaded videos cannot have their file replaced, so the backlog going public this week performs like the old format regardless.

- Schedule compression ran from sync: Future Work's last slot moved 2026-12-02 -> 2026-11-25, Escape Velocity 2026-12-09 -> 2026-11-28, Trade Winds mostly moved (one straggler on 2026-12-03 waits for the per-run cap). All three channels now have 2-3 uploads a day through 2026-11-24.
- Banked bundles were rendered before the hook card existed. Commit 21bcc05: release now burns the card onto each banked Short (one ffmpeg re-encode, audio copied) before upload, so bundles released from the next sync carry it.
- Dispatched one public produce run per explainer channel (new scripts, subject-first titles, hook card, same-day Shorts) so the first fully new-format bundles go public at the next cron slots (2026-11-19/20) rather than after the bank.
- First readable signal: 2026-11-21 (48 h of public life on card-bearing Shorts). Compare "Viewed vs swiped away" in Studio and retention via `scripts/growth_snapshot.py` for Shorts published on/after 2026-11-19 against the round-2b table.


## Thumbnail audit, 2026-11-19 (owner: "why are thumbnails not working, where is CTR")

### Findings

- Escape Velocity's channel returns `longUploadsStatus: eligible` (Future Work, Trade Winds, Ten Tongues: `allowed`). "eligible" means the channel has not completed phone verification, and YouTube rejects `thumbnails.set` on unverified channels. Every Escape Velocity long video has therefore carried an auto-picked frame, including one with a burned caption, and the code only logged a warning. This should have been caught at channel setup; it was not.
- Future Work and Trade Winds do get our custom thumbnails, and they are weak: a random stock frame plus three vague words ("NOT SO SAFE", "WHO KEEPS IT") that name nothing. Research consensus (vidIQ's 2026 study of 500 breakout videos, several design guides): 1-5 words that say what the video is about, one dominant element, high contrast. Sources: [vidIQ thumbnail tips](https://vidiq.com/blog/post/youtube-thumbnail-tips/), [vidIQ CTR designs](https://vidiq.com/blog/post/youtube-custom-thumbnails-ctr/), [awisee stats](https://awisee.com/blog/youtube-thumbnail-best-practices).
- Ten Tongues uses a typographic card: fine as is.
- Click-through rate: not available in the YouTube Data or Analytics API (only averageViewPercentage is; that is what the `ctr` column holds). Impressions and CTR exist only in YouTube Studio's Reach report. Reading them per channel is a browser job and needs the owner signed in to Google in the browser pane.

### Shipped

- Thumbnail failures are now errors with the API reason, and the rejected image is kept in Storage (`thumbs/<video id>.jpg`) with a `yt_thumbnail_pending_<video id>` setting. Sync retries `thumbnails.set` for each channel (50 units each, reserved) and clears the row on success, so the moment Escape Velocity is verified its scheduled uploads get their thumbnails without re-rendering. Already-public Escape Velocity longs keep their auto frames (their thumbnails were not retained).
- New thumbnail design (`pipeline/thumbnail.py`): text is 2-5 words that name the subject and/or the number (prompt rule; "never a vague teaser"), set large in up to three lines with the last line in the channel accent, over the sharpest clean frame (edge/contrast score with a penalty for single-hue placeholder cards), with the left 60% darkened and an accent bar. Verified on real frames.
- Tests: `tests/test_thumbnail_design.py` (3). Suite: 423 passed.

### Owner

- Verify Escape Velocity's phone in YouTube Studio (same steps as Ten Tongues on 2026-11-16). Until then no custom thumbnail can be set on that channel.
- Sign in to Google in the browser pane so I can read Reach (impressions, CTR) per channel and log it in round 3.


### Studio Reach, read 2026-11-19, all five channels (last 28 days unless noted)

| channel | long impressions | long CTR | long views / AVD | long traffic | Shorts stayed / swiped | Shorts views (engaged) |
|---|---|---|---|---|---|---|
| Future Work Explained | 600 | 4.7% | 105 / 1:51 | search 35%, direct 18%, browse 18% | 47.7% / 52.3% | 464 (214) |
| Trade Winds Report | 680 | 2.1% | 74 / 2:21 | browse 58%, search 34% | 58.4% / 41.6% | 1.6K (903) |
| Escape Velocity | 1.4K | 1.3% | 74 / 2:01 | search 66%, suggested 20% | 40.4% / 59.6% | 2.8K (1.1K) |
| Ten Tongues | 357 | 0.8% | 4 / 1:39 | suggested 75% | 35.1% / 64.9% | 917 (340) |
| Frame and Argument | first video, 1 day | 0.6% | 19 / 0:42 | | | |

Reading:
- Click-through: Future Work's 4.7% is the only normal number; Trade Winds 2.1%, Escape Velocity 1.3% (never had a custom thumbnail: verified today 2026-11-19, `longUploadsStatus` now `allowed`, sync retrying pending thumbnails), Ten Tongues 0.8% and Frame and Argument 0.6% are failing. Ten Tongues' typographic card gets impressions from Suggested but nobody clicks a word on a dark gradient; it needs the same subject-first treatment with the word's translations visible, which is a separate change.
- Impressions are tiny everywhere (357 to 1.4K a month). Titles and thumbnails only matter once a video is shown; the long videos are barely shown at all, and what shows comes mostly from search and browse, so keyword-first titles are the right fix.
- Shorts: only Trade Winds clears 50% stayed-to-watch; Ten Tongues (35%) and Escape Velocity (40%) lose most viewers in the first seconds. Escape Velocity still has the most Shorts views because space topics are named things. The hook card and subject-first hook titles target exactly this column; judge again on 2026-11-21.
- Ten Tongues Shorts: four of the top five are Japanese, Russian, Italian and Urdu. Language-specific Shorts find a language-specific audience; the English long episode (4 views) does not.


### Thumbnail backfill, 2026-11-19

- Escape Velocity verified by the owner (API now reports `longUploadsStatus: allowed`).
- `scripts/backfill_thumbnails.py --channel <key> [--apply]`: for every scheduled private long video, one small model call writes 2-5 subject/number words plus a stock-image query, a frame is fetched through the normal footage providers (the rendered video is not on this machine), the new design is rendered and `thumbnails.set` is called (50 units each). Applied to Escape Velocity, Future Work and Trade Winds; Ten Tongues' three scheduled episodes got the new card (word large on the brand colour, three translations large in their own scripts on the dark panel; the old dark gradient with six tiny chips had 0.8% CTR).
- Judge: Studio CTR per channel on 2026-11-26 against today's table (FW 4.7%, TW 2.1%, EV 1.3%, TT 0.8%).


## Round 3: 2026-11-23 (owner target: 10,000 views per long video, 40,000 per Short)

### Scoreboard (YouTube API, all public uploads; `scripts/yt_scoreboard.py`)

| channel | kind | n | median views | best | best as % of target | median % viewed |
|---|---|---|---|---|---|---|
| futurework | long | 14 | 8 | 25 | 0.25% | 16 |
| futurework | short | 45 | 10 | 92 | 0.23% | 38 |
| tradewinds | long | 11 | 1 | 59 | 0.59% | 12.5 |
| tradewinds | short | 42 | 21 | 265 | 0.66% | 53 |
| escapevelocity | long | 11 | 4 | 27 | 0.27% | 10 |
| escapevelocity | short | 45 | 24 | 620 | 1.55% | 37.5 |
| tentongues | long | 6 | 3 | 30 | 0.3% | 42 |
| tentongues | short | 59 | 24 | 799 | 2.0% | 40 |

Honest distance: the best video on the network is at 2% of its target; no video is within 50x. Frame and Argument skipped (no channel.json key for the scoreboard yet).

### Diagnosis

- The network's top Shorts are Ten Tongues per-language words (Rice/Tea in Russian 799/576, Bread in Japanese 459, Tea in Portuguese 389): 27-35 s, titles that match what people type. Explainer Shorts run 48-54 s and median 10-24 views.
- Long videos get almost no impressions; what they get is mostly search. Titles that match real search phrasing are the only free lever there.
- Newest Trade Winds Shorts (first card-bearing ones) are at 27-40 views inside one day against a channel median of 21: too early to call, but the right direction.

### Shipped

- `pipeline/search_demand.py`: YouTube autocomplete (free, keyless) as a demand signal. Ideation sees a relevance-weighted demand score per headline (completions that extend a specific 2-3 word phrase from it; "starship flight 15" 70, "strait of hormuz" 50, abstract policy headlines 0) and prefers searched subjects when candidates are close. The script prompt gets up to eight real search phrases and must use one near the start of the main title and one Short hook_title where it fits honestly. Fails soft; tests never touch the network.
- Shorts length experiment: of each video's four Shorts, 1 and 3 are QUICK (50-70 words, about 20-28 s, loop ending) and 2 and 4 STANDARD (75-110 words). `tighten_shorts` enforces each budget. The scoreboard records duration, so the loop compares under-30 s against 35-45 s Shorts directly.
- `scripts/yt_scoreboard.py`: read-only scoreboard from the YouTube API (no Supabase), saved to `data/scoreboard/<date>.json` for trend lines.
- Tests: `tests/test_search_demand.py` (5). Suite: 429 passed.

### Loop

From today the growth loop runs every 6 hours as a scheduled task: scoreboard, compare with the previous snapshot, change one thing with evidence, test, commit, log here. Owner actions live in the growth to-do artifact.

- Owner to-do list: https://claude.ai/artifact/MYKD1Jzf9dJqPdSsHcEnbZ (source `docs/growth-todo.html`; tasks in its `todos` collection, scoreboard in `meta/scoreboard`). The owner ticks items; the loop reads them and adds new ones only for genuinely owner-only work.
- Scheduled task `growth-loop-6h` (Claude app, every 6 hours at :15 local) runs the loop. It runs while the app is open and catches up on next launch.
- Browser pane lost its Google sign-in again (2026-11-23), so today's indexing batch and Studio reads wait for the owner to sign in (to-do item 'Sign in to Google in Claude's browser pane').

- 2026-11-23 later: owner signed in to Google in the pane. Search Console: indexed pages 2 -> 11 since the first indexing requests (19 discovered-not-indexed, 1 crawled-not-indexed). Requested indexing for 8 more articles (nist-voluntary-ai-guidance, why-shipping-one-container, webb-3i-atlas, ai-spending-and-jobs, esa-hera, ai-layoff-rehire, us-canada-50-percent-tariff, how-to-spot-fake-job-postings). Two left for tomorrow: the long-slug starship-flight-15 and dutch-government articles.
- Thumbnail backfill applied to every scheduled long video: Escape Velocity 5, Future Work 7, Trade Winds 5 (17 thumbnails, 50 units each), all subject-first ("STARSHIP'S 3 GATES", "GOLDMAN: LAYOFFS DELAYED", "HORMUZ WAR RISK", "$463M NO SALE"). Judge CTR in Studio Reach from 2026-11-30 against FW 4.7%, TW 2.1%, EV 1.3%.
- 2026-11-23: owner confirmed all five Facebook Pages active after the 19 Nov lock. Invited friends from all five Pages in the browser (8 eligible friends each; Facebook offers only friends, not the profile's ~196 followers). Expect at most a handful of Page likes; Facebook reach still depends on Reels watch time.
- 2026-11-23: Bing Webmaster Tools set up at the owner's request: signed in with Google, granted view-only Search Console access, imported https://hub.ammaad.online/ with its sitemap (covers Bing, DuckDuckGo, Yahoo). New articles already ping IndexNow (pipeline/article.py), which Bing reads.
- 2026-11-23: pages_manage_metadata added to the Meta app's Pages use case (Ready for testing). Graph API Explorer prepared with 12 permissions. Owner still has to generate the user token (consent popup), run scripts/meta_page_env.py --all and update the five META_* secrets; then the loop can set each Page's website to https://hub.ammaad.online/c/<channel>.
- 2026-11-23: owner refreshed the five Page tokens (scripts/meta_page_env.py --all). pages_manage_metadata verified: Page websites set to the hub channel pages for Future Work, Trade Winds and Escape Velocity; Ten Tongues kept https://www.youtube.com/@tentongues (no hub channel page, /c/tentongues is 404).


## Loop run: 2026-11-23 12:08 UTC

### Scoreboard (`data/scoreboard/2026-11-23T12.json`)

| channel | long n / median / best | short n / median / best | median % viewed (long / short) |
|---|---|---|---|
| futurework | 14 / 8 / 25 | 45 / 11 / 92 | 16 / 38 |
| tradewinds | 11 / 1 / 59 | 42 / 21 / 265 | 12.5 / 53 |
| escapevelocity | 11 / 4 / 27 | 45 / 24 / 620 | 10 / 37.5 |
| tentongues | 6 / 3 / 30 | 63 / 23 / 846 | 42 / 40 |
| filmreview (Frame and Argument) | 1 / 73 / 73 | 4 / 97 / 407 | 12 / 26.5 |

Since this morning's round 3: "Rice in Russian" 799 -> 846 (best on the network, 2.1% of the Short target); four new Egg Shorts and the Egg long episode are under a day old (0-1 views). Trade Winds' newest Short ("The Queue Costs More Than the Tax") is at 60 views/day in its first 12 h, three times the channel median. Nothing is within 47x of target.

Frame and Argument is in the scoreboard from today (commit 797b7e3, `channel_for()` uses `FilmReviewChannel`). After four days it is, per video, the network's strongest channel: its single long recap (73 views) beats every other channel's best long video, and its Shorts median (97) is four times anyone else's; best "Heartland: The Confession That Broke Nashville" 407 at 31 s. Small samples (n=1 and n=4), but the direction is clear. Rows added to the owner's to-do scoreboard.

### Shipped

- 8b5f404 Ten Tongues on the hub. `pipeline/words_article.py` builds one article per published episode from `content.qa_notes.words_episode` with no model calls: "RICE in 10 languages" with a word table (native script, romanisation, IPA), an example-sentence table, one "How to say rice in <language>" section per language (memory hook, usage note), the YouTube embed and a search-shaped FAQ ("How do you say rice in Russian?", Japanese, Spanish, Hindi, French: the languages whose Shorts draw most). New episodes get theirs after a successful upload (`words.py`). Scheduled episodes are dated at the video's `publishAt`, so the hub shows the article when the video goes public; Facebook article shares now skip not-yet-live articles (the backfill sharer picked newest first and would have posted a 404 link). The hub lists Ten Tongues, the About page names four channels, and Instagram links use each channel's real `instagram_handle` (they used the YouTube handle, which is wrong for all four).
- Backfilled 8 articles: bread, milk, tea, coffee, rice, salt, egg (live) and fruit (live 2026-11-24 07:00 UTC). https://hub.ammaad.online/c/tentongues now returns 200; Ten Tongues' Facebook Page website set to it via the Graph API (verified).
- Tests: `tests/test_words_article.py` (7). Suite: 440 passed.

### Not done, and why

- Indexing requests for the Ten Tongues articles: today's 8 were used this morning. Next run (2026-11-24): starship-flight-15, dutch-government, then the rice, tea and bread articles (the words with the strongest Shorts).
- Quick vs standard Shorts: the experiment started today, so no side has public Shorts older than 48 h. Judge from 2026-11-26.
- `retry` workflow runs failed today on old Instagram/Facebook publications whose media is gone (`media_not_recoverable`); expected and harmless, dispatched by another session. The 11:34 bank failure is left to the stockpile session.

### Measuring

- Ten Tongues hub articles: impressions and clicks in Search Console from 2026-11-30 for "how to say <word> in <language>" queries.
- Frame and Argument: whether the Shorts median holds as n grows past 10.


## Loop run: 2026-11-23 13:23 UTC

### Scoreboard (`data/scoreboard/2026-11-23T13.json`)

| channel | long n / median / best | short n / median / best |
|---|---|---|
| futurework | 13 / 8 / 25 | 46 / 10 / 92 |
| tradewinds | 11 / 1 / 59 | 42 / 21 / 265 |
| escapevelocity | 11 / 4 / 27 | 47 / 24 / 620 |
| tentongues | 6 / 3 / 30 | 64 / 25 / 922 |
| filmreview | 1 / 73 / 73 | 4 / 97 / 407 |

Since 12:08: "Rice in Russian" 846 -> 922 (2.3% of the Short target, still the best on the network). "Egg in French" reached 61 views in its first ~5 h (244/day), the fastest start of any Ten Tongues Short. Best long is still Frame and Argument's 73 (0.7% of target). One-off items A and B from the owner's 2026-11-23 brief were both already committed (797b7e3, 8b5f404).

### Finding: Ten Tongues language order is confounded with posting hour

Median views per Ten Tongues Short by language (7 words, n=6-8 each): Russian 239, Japanese 127, Italian 118, then Urdu 29, French 28, Spanish 24, Hindi 21, Mandarin 14, Bengali 12, Portuguese 11. Children post hourly in a fixed order from 09:00 UTC (Mandarin 09, Hindi 10, Spanish 11, French 12, Bengali 13, Portuguese 14, Russian 15, Urdu 16, Japanese 17, Italian 18). The three winners are three of the last four slots, so "Russian learners" and "15-18 UTC is a better hour" cannot be told apart from this data.

### Shipped

- c742e04 `rotate_shorts_order` (channel.json, on for Ten Tongues): child Shorts' slot order shifts by one each day (keyed on the parent's publish date), so over ten days every language takes every hour once. Reschedule/compress keeps the order because it sorts by existing `publish_at`. Test in `tests/test_schedule.py`; suite 443 passed.
- Community posts (browser, owner-approved): Future Work "Pilot or funded?" (closing question + link) and Ten Tongues EGG. Escape Velocity's Starship video goes public at 16:00 UTC; post it next run.

### Not done, and why

- Indexing requests: today's 8 were used this morning. Next UTC day: starship-flight-15, dutch-government, then /c/tentongues and the rice, tea, bread, egg, salt articles.
- The scheduled task prompt still contains the 2026-11-23 one-off block (A, B); removing it needs an approval the unattended run cannot give. Both items are done, so later runs should skip it.
- Two `recap` regenerate runs failed at 13:16 ("Project not found in approve/ or review/"): a dispatch for a project that is not in Drive, started by another session; not a code fault.

### Measuring

- Rotation: from the next Ten Tongues episode (2026-11-24 onward), compare views at 48 h by posting hour vs by language. Judge on 2026-12-04 (10 rotated episodes). If hour dominates, move `shorts_hour_utc` to the winning window; if language dominates, give Russian/Japanese/Italian the best slots and test a second Short format for them.
- Quick vs standard Shorts: judge from 2026-11-26.


## Loop run: 2026-11-23 19:25 UTC

### Scoreboard (`data/scoreboard/2026-11-23T19.json`, deduplicated)

| channel | long n / median / best | short n / median / best |
|---|---|---|
| futurework | 13 / 8 / 25 | 42 / 10 / 92 |
| tradewinds | 11 / 1 / 59 | 43 / 21 / 265 |
| escapevelocity | 12 / 3.5 / 28 | 41 / 24 / 620 |
| tentongues | 6 / 3.5 / 30 | 69 / 27 / 921 |
| filmreview | 1 / 73 / 73 | 4 / 103 / 416 |

Since 13:23: flat. "Rice in Russian" 921 (2.3% of the Short target) is still the best; best long is Frame and Argument's 73 (0.7%). New today: Escape Velocity "When Will Humans Fly on Starship? 3 Gates Left" (public 16:00, 0 views at 3 h), Future Work "Pilot or funded?" (1 view at 14 h), Trade Winds "Trace Your Avocado Tonight" (11 views in ~5 h, 44/day, twice the channel median).

### Shipped

- Scoreboard fix: the uploads playlist returned 23 Future Work videos twice (265 rows, 242 unique), inflating n and skewing medians (the 13:23 snapshot's FW long n flipped 14 -> 13 for the same reason). `channel_videos()` now dedupes ids before `videos.list`; `tests/test_yt_scoreboard.py`. Suite 445 passed. Earlier snapshots may carry duplicates; compare by unique id.

### Finding: the quick vs standard Shorts experiment cannot be judged on 2026-11-26

The explainer calendars are full of Shorts made before the experiment (released stockpile bundles and older productions). Every explainer Short going public today is 46-52 s. YouTube publications scheduled from now: Future Work runs to 2026-12-31, Trade Winds and Escape Velocity to 2026-12-05/07. The first QUICK Shorts (LinkedIn CEO episode, 56 and 63 words) go public on 2026-12-30. Ten Tongues Shorts are all 27-35 s, so they don't test length either. New judge date: early January, unless the backlog drains faster.

Candidate for the next run (not done unattended, because it moves ~40 scheduled `publishAt`s and costs quota): raise explainer `max_youtube_per_day` from 3 to 4 so the backlog of five-week-old news Shorts drains sooner and the experiment starts earlier. Weigh it against the quota (compress costs 51 units per moved video; the general reserve must hold).

### Not done, and why

- The browser pane is signed out of Google again (YouTube shows "Sign in", Search Console shows the landing page). Blocked: the Escape Velocity Community post, today's indexing requests (starship-flight-15, dutch-government, Ten Tongues rice/tea/bread/egg/salt) and the Studio Reach read. Owner to-do added: "Sign in to Google in Claude's browser pane again". Community post text, ready to paste: "So tell me, which gate do you think breaks first: refuelling, the Moon, or certification? https://youtu.be/xAxaTViQdSs"
- No owner to-do items were newly ticked since 13:23.
- Workflows: the only failure in the last 30 runs is the 16:43 `recap` run (another session's dispatch).

### Measuring

- Ten Tongues hour vs language rotation: judge 2026-12-04.
- Quick vs standard Shorts: first quick explainer Shorts go public 2026-12-30; judge in January (see above).
- Thumbnail CTR in Studio Reach from 2026-11-30 (needs the Google sign-in).


## Loop run: 2026-11-24 06:50 UTC (LunaRoute, headless — blocked run, honest report)

**This run could not measure, test, or commit.** The headless session's permission system blocked
every execution and write command: all Python (scoreboard, pytest), `gh run list`, `curl` to the
autocomplete endpoint, WebSearch/WebFetch, `git pull --rebase`, and even `git add`/`git commit`
required an approval nothing in this run could give. Only read-only file and git commands worked.
No scoreboard was taken; no claim below relies on numbers newer than the 2026-11-23T19 snapshot.
The code fix below is written to disk but **uncommitted and untested** — the next permissioned
run must run `PYTHON_DOTENV_DISABLED=1 .venv/bin/python -m pytest tests -q` and commit
`pipeline/publish/__init__.py` + `tests/test_short_long_link.py` (plus this log) if it passes.

### Finding (from code reading, not new measurement): queued parents were breaking the Short-to-long funnel link

`publish_short` resolves the `{LONG_URL}` placeholder only when the long URL is known at call
time. When the long upload queues (quota bucket or expired OAuth), every child Short goes to
YouTube later through the drain path, which used the DB description verbatim: explainer legacy
stubs went up with the literal text `{LONG_URL}`, and words-format Shorts had the placeholder
stripped to an empty string at production time (the DB row itself was overwritten), leaving
`Full episode, all 10 languages:` dangling with nothing after it. Both lose the only link from
a Short to its long video — the pinned backlog item "pinned comment or description link from
each Short to its long video" was already half-broken in the queue case.

Fix (working tree, not committed): `short_description` now keeps the placeholder when the URL
is unknown so the DB row stays resolvable; `_youtube_publish` resolves it from the parent's
publication row at upload time (no API call, no quota) or drops the unresolvable line; words
Reel captions never leak the placeholder to Instagram/Facebook. Tests: `tests/test_short_long_link.py`
(8 cases: drain resolution for explainer + words, drop-when-unresolvable, untouched normal path,
`parent_long_url`, placeholder persistence, Reel caption guard). **Not run — no Python available.**

### Scoreboard (stale: 2026-11-23T19 snapshot, unchanged since)

Best long: Frame and Argument recap 73 (0.7% of 10,000 target). Best Short: "Rice in Russian" 921
(2.3% of 40,000). Ten Tongues per-language Shorts remain the network's strongest median (27 vs
10-24 elsewhere). No video on any channel is within 40x of target.

### What a browser-capable / permissioned run should do next (in order)

1. Run the test suite; if green, commit and push the fix above (files are already in the working tree).
2. Take the scoreboard (`scripts/yt_scoreboard.py`) — last snapshot is 11 h old; compare the 2026-11-23
   egg/salt/rice Shorts at ~1 day old (Egg in French was 124 views at 5 h, 401/day — the fastest
   Ten Tongues start yet; check whether it held).
3. Search Console: request indexing for starship-flight-15, dutch-government, then the Ten Tongues
   rice, tea, bread, egg, salt articles (8/day cap; none requested since 2026-11-23 morning).
4. YouTube Studio Reach (impressions, CTR, stayed-to-watch) for all five channels via the account
   switcher; log them here. Escape Velocity needs its phone verified first (owner to-do).
5. Community post for the Escape Velocity Starship video (text ready in the 2026-11-23 19:25 entry),
   plus a post for the 2026-11-24 episodes if any went public.
6. `gh run list --limit 30`: check produce/shorts/words overnight runs; the words run (03:30 UTC)
   should have produced the 2026-11-24 episode — confirm it published and its Shorts' descriptions
   now carry real links (this fix's first live test if the parent had queued).

### Measuring

- Ten Tongues hour vs language rotation: judge 2026-12-04 (unchanged).
- Quick vs standard Shorts: first quick explainer Shorts 2026-12-30; judge January (unchanged).
- After this fix ships: audit live Shorts' descriptions for `{LONG_URL}` or dangling `Full video:`/
  `Full episode` lines (a DB query for `description LIKE '%{LONG_URL}%'` on `status='published'`
  rows finds how many past uploads were affected; those can only be fixed by videos.update, which
  costs 50 units each — decide by count).
- Egg in French (fastest Ten Tongues start): whether the 401/day held past 24 h.


## Loop run: 2026-11-24 ~14:00 UTC (LunaRoute, headless — second blocked run; content-quality pass Q1/Q2/Q3 written, code prepared)

**This run could not execute or commit.** Same permission wall as the 06:50 run: every Python
invocation (scoreboard, pytest), `gh`, `curl`, `git add`/`git commit`/`push` required an approval
this unattended session could not give; only read-only file/git commands and the file tools worked.
No new scoreboard snapshot (last is `2026-11-23T19.json`; the analysis below uses it). The 06:50
fix (`pipeline/publish/__init__.py` + `tests/test_short_long_link.py`) is still uncommitted and
untested in the working tree; this run's changes are also on disk, uncommitted.
**Next permissioned run: run the suite once, then commit both batches** (file list at the end).

### Scoreboard (stale, from `2026-11-23T19.json`; unchanged snapshot)

| channel | long n / median / best | short n / median / best |
|---|---|---|
| futurework | 13 / 8 / 25 | 42 / 10 / 92 |
| tradewinds | 11 / 1 / 59 | 43 / 21 / 265 |
| escapevelocity | 12 / 3.5 / 28 | 41 / 24 / 620 |
| tentongues | 6 / 3.5 / 30 | 69 / 27 / 921 |
| filmreview | 1 / 73 / 73 | 4 / 103 / 416 |

Best long: Frame and Argument 73 (0.7% of 10,000). Best Short: Ten Tongues "Rice in Russian: ris"
921 (2.3% of 40,000). No video is within 40x of target.

### Content-quality pass — Q1: rank channels/formats (from the 2026-11-23T19 snapshot)

Per-video strength (median views): filmreview 103 > tentongues 27 > escapevelocity 24 >
tradewinds 21 > futurework 10 (Shorts). Average % viewed: tradewinds Shorts 53.5% is the best of
the explainers (bm_george, +0%), escapevelocity and futurework 38%, filmreview 26.5%, tentongues
40%. Longs: tentongues 42% > futurework 16% > tradewinds 12.5% > filmreview 13% > escapevelocity 10%.

Top 5 Shorts on the network (views; views/day where young): "Rice in Russian: ris" 921 (406/day),
"Tea in Russian: chay" 576 (138/day), "Bread in Japanese: pan" 459 (63/day), "The rescue didn't
doom Swift" 620 (51/day), "Salt in Japanese: shio" 406 (369/day, fastest start anywhere; "Egg in
French: oeuf" 124 in ~5 h, 401/day, same pattern). Best explainer Shorts after those: "Freight up
342 percent. Demand isn't." 265 (75% retention), "Only 5 Starship Launches This Year?" 384 (64%),
"Starlink Dies in Five Years, On Purpose" 120 (60%), filmreview "Heartland: The Confession That
Broke Nashville" 416 (206/day).

Bottom Shorts (views): "Where can a falling telescope land?" 3, "Voyager's silences aren't
mysterious" 8, "The Small Rocks Are the Dangerous Ones" 10, "Nobody Lost the Pipe" 7, "The
savings target came before the AI plan" 2, plus futurework's concept batch ("Being Right Is No
Longer Enough" 4, "The Two Column Job Check" 1, "Connecticut Is Counting. So Should You" 1).
Scripts live in the DB; the titles carry the pattern, which is the actionable part.

### Q2: what winners do differently (now written into persona/formulas.md and every style.md)

1. The exact search phrase in the first three title words, with the answer in the title.
   "Rice in Russian: ris": phrase + colon + answer. The answer being "spoiled" costs nothing;
   searchers type "how to say rice in Russian" and click the title that already confirms.
2. Winners open on a checkable fact, number, or named actor; losers open on a concept.
   "Four hundred thousand dollars per box" vs "Ignore the ban. Find the exemption."
3. Contradiction shape: fact, then flipped assumption. "Freight up 342 percent. Demand isn't."
   "Teams wasn't hacked. That's the problem." "Starlink Dies in Five Years, On Purpose."
4. Gerund/adjective-led titles underperform everywhere ("Being Right...", "Ignore...", "Find...").
   Banned in prompts now.
5. Duration: winning Shorts are 26-35 s (words) and 31-50 s (explainers); every 60 s+ Short
   underperforms. (The quick/standard experiment still starts 2026-12-30; the backlog is full
   of pre-experiment Shorts.)
6. Voice/pace: channels whose winners hold 40-75% (tradewinds bm_george +0%, tentongues af_bella
   -4%) speak at or below 1.0x; the two +rate channels (futurework +4%, escapevelocity +2%) hold
   38%. Correlation, not proof; the A/B below tests it.

### Q3: voice decisions (playbook item 34, one channel first)

- A/B started: escapevelocity. Worst long retention (10%) and low Shorts retention (38%). Its
  style.md now requires the first sentence of every video/Short to be slower and punchier (under
  ten words, number or mission name last); the body keeps its quick bursts. Judge at 48 h per
  video against the 2026-11-23 baseline from 2026-12-01. If Shorts move 38% to 45%+ and longs
  10% to 14%+, extend to futurework; if flat, revert and try Kokoro rate +2% to -0% instead
  (needs the permissioned run; render tests exist).
- tradewinds (+0%, 53.5%, best explainer retention) and tentongues (-4%, 40%) unchanged: no
  evidence supports touching the network's two best-retaining voices.
- futurework am_michael +4% (38%): hold until the escapevelocity A/B reads.

### Shipped this run (written to disk; commit pending a permissioned run)

- persona/formulas.md: six-block spine (playbook items 1, 6, 11, 12) replacing the five-part
  sequence, with strongest-evidence-before-40% and framework-by-0:40; new "Title rules that
  separate winners from losers" and voice-delivery sections from the Q2 findings.
- channels/{futurework,tradewinds,escapevelocity,tentongues,filmreview}/style.md: per-channel
  "Network findings 2026-11-24" sections, kept distinct per the inauthentic-content rule;
  escapevelocity carries the voice-pacing A/B (item 34).
- pipeline/script.py: prompt enforces the six-block spine, named-actor-or-number in the first
  40 words, "title/hook/thumbnail state the same claim" (items 2, 4), two attributed quotes in
  the evidence block (item 5), gerund/adjective title ban; new `opening_names_actor_or_number()`
  warning (item 1's measurable half; a warning, not a reject, so a paid script is never stranded);
  the hook-rewrite prompt now demands the same claim and the 40-word rule.
- pipeline/shorts_daily.py: the same claim-first, searchable-subject, no-gerund rules in the
  daily prompt and the DAILY_SCHEMA hook_title description.
- pipeline/ideate.py: topic rubric (viral potential, brand fit, series potential, production
  feasibility; item 9), rising-not-saturated (item 7), and the required "what everyone else
  missed" own-angle clause (item 8).
- tests/test_content_quality.py: 9 tests (validator behavior including spoken-number and
  sentence-start handling; prompt content pinned so a refactor cannot silently drop the rules).

Note: `tests/test_reels_follow_speed.py` was modified by another session during this run (a
follow_youtube_to_reels skip-quietly test); left untouched and out of both commit batches.
`scripts/tmp_failed_inventory.py` (untracked, owner-approved inventory script from the 06:50
session) also left as-is.

### Files for the next permissioned run to commit (after the suite passes)

Batch A (06:50 run): `pipeline/publish/__init__.py`, `tests/test_short_long_link.py`.
Batch B (this run): `pipeline/script.py`, `pipeline/shorts_daily.py`, `pipeline/ideate.py`,
`persona/formulas.md`, `channels/{futurework,tradewinds,escapevelocity,tentongues,filmreview}/style.md`,
`tests/test_content_quality.py`, `docs/growth-log.md`.
Pre-existing working-tree changes (`.gitignore` .env.* line, `AGENTS.md` tradewinds-locked note,
`docs/growth-log.md` up to the 06:50 section) belong to the earlier run; include them in the
same push since they are the same workstream.

### Playbook items (all 35; running table)

| # | Item | Status |
|---|---|---|
| 1 | Six-block spine; first-40-words named actor/number | applied (f93a328): six-block spine in the script prompt; warning-only first-40-words check |
| 2 | Hook = "[Actor] just [verb] [number]"; hook card = first spoken sentence | applied (f93a328): hook prompt + hook card = first spoken claim |
| 3 | Thumbnail: subject+object, <=3 words, strong verb, tone colour | applied (this commit): thumbnail_text 2-3 words with a strong verb or key number; design from 2026-11-19 |
| 4 | Title "[claim], [authority] just confirmed it"; same claim in title/hook/thumbnail | applied (f93a328): claim-first title pattern; title, first sentence and thumbnail state one claim |
| 5 | Two attributed quotes/excerpts in the evidence block | applied (f93a328): two attributed quotes in the evidence block |
| 6 | Context beat right after the hook | applied (f93a328): context beat after the hook |
| 7 | Recency scan; rising-not-saturated preference | applied (f93a328): rising-not-saturated rule in ideation; news fetched every run |
| 8 | "What nobody covered" own-angle; rival-transcript mining | applied (f93a328): 'what everyone else missed' angle clause; rival-transcript mining skipped (no rival ingestion, and copying rivals is item 35's caveat) |
| 9 | Topic rubric: rising, brand fit, series potential, feasibility | applied (f93a328): 1-5 rubric (viral, fit, series, feasibility) in ideation |
| 10 | Answer-first hub articles: question H2s, 40-60 word answers, FAQ | applied (this commit): article section headings are search questions, each opening with a 40-60 word direct answer |
| 11 | Application block before CTA | applied (f93a328): application block before the CTA |
| 12 | Simple CTA; no business pitch | in place: simple CTA, no business pitch (re-affirmed in the spine) |
| 13 | Never overstate; verify digits in art text | applied (f93a328): review_script.art_text_mismatch flags art digits/currency the narration never states (K/M/B aware) |
| 14 | Thumbnail refine loop; winners as style reference | owner: no image model to iterate on; use YouTube Studio Test & Compare (3 thumbnails per new long video), see owner actions |
| 15 | Per-script review checklist as a QA step | applied (f93a328): per-script review checklist (strategy, voice, accuracy, CTA) logged before QA |
| 16 | Home tab: featured video, playlist sections, trailer | owner: Home tab layout (see owner actions) |
| 17 | Channel description: unique first sentence, cadence, links | owner: channel descriptions (see owner actions) |
| 18 | Watermark, avatar, banner 2048x1152 | owner: watermark, avatar, banner upload (see owner actions) |
| 19 | Opinionated myth-busting post per long video; link in first comment | owner/browser: posting is manual or the loop's browser run; the text comes from the video's closing question and contrarian Short |
| 20 | 8-12 repurposed pieces per long video | in place: each long video already yields 4 Shorts, 4 Instagram Reels, 4 Facebook Reels, a hub article, a Facebook link post and a Community post (about 15 pieces) |
| 21 | Monthly explicit ask; proof-screenshot images | owner: monthly explicit ask and proof screenshots (content decision) |
| 22 | Pin and refresh a Community post per long video | owner/browser: pin and refresh a Community post per long video |
| 23 | Organization schema with sameAs; validate rich results | applied (f93a328): Organization schema with sameAs in hub/src/lib/seo.ts; owner validates in Rich Results Test |
| 24 | robots.txt allows AI crawlers; llms.txt; fast SSR | applied (f93a328): hub/public/llms.txt; robots.ts already allows all crawlers; pages are SSR/ISR |
| 25 | Definition pattern; 100-300 token self-contained sections | applied (this commit): definition pattern and 100-300 word self-contained sections in the article prompt |
| 26 | Topical-authority publishing on a defined topic set | in place: topics come from each channel's fixed niche_keywords and four topic_playlists (a defined topic set) |
| 27 | Off-site mentions; AI-citation testing | owner: off-site mentions (Reddit, publications) and AI-citation testing |
| 28 | Query fan-out: sub-question articles | applied (this commit): FAQs are the follow-up sub-questions (query fan-out) |
| 29 | EEAT: author schema, visible sources | in place: Article JSON-LD author (channel organisation), visible linked sources in evidence boxes |
| 30 | Weekly metrics loop feeding prompt updates | in place: this growth loop plus the weekly persona review |
| 31 | Series potential in topic planning | applied (f93a328): series potential scored in the ideation rubric |
| 32 | Commit to one repurposing style for 3 months | owner: commit to one repurposing style for three months (strategy decision) |
| 33 | Keep testing topics continuously | in place: the loop keeps testing topics continuously |
| 34 | Slower, punchier hook line; A/B on one channel | applied (this commit): voice.hook_rate slows only the first paragraph; A/B on Escape Velocity (-6% hook, +2% body), judged from 2026-12-01 |
| 35 | Do not copy huge-channel tactics blindly | standing rule: own data before huge-channel tactics |

### Owner actions from the playbook (for the to-do artifact; this run cannot write to it)

- Item 16: set each channel's Home tab: featured video = the channel's best performer, playlist
  sections from the topic playlists, trailer optional. Studio > Customization > Layout.
- Item 17: rewrite each channel description: unique first sentence, signature phrase, why trust
  us, upload cadence, one free link to the hub.
- Item 18: upload the 2048x1152 banner from assets/brand/<key>/, confirm avatar and handle match
  across YouTube/IG/FB, enable the video watermark.
- Item 22: pin each long video's Community post (two posted 2026-11-23; the Escape Velocity
  Starship post text is ready in the 2026-11-23 19:25 entry).
- Item 27: Reddit mentions of the hub in relevant communities; log them for the AEO citation test.
- Standing: sign in to Google in the browser pane (blocks Search Console indexing, Studio Reach,
  Community posts); verify Escape Velocity's phone at youtube.com/verify (thumbnails still failing).

### What a browser-capable / permissioned run should do next (in order)

1. Run `PYTHON_DOTENV_DISABLED=1 .venv/bin/python -m pytest tests -q`. If green, commit and push
   BOTH batches: (a) 06:50's `pipeline/publish/__init__.py` + `tests/test_short_long_link.py`;
   (b) this run's `pipeline/script.py`, `pipeline/shorts_daily.py`, `pipeline/ideate.py`,
   `persona/formulas.md`, the five `channels/*/style.md`, `tests/test_content_quality.py`, and
   this log. If any test fails, fix it first; do not commit red.
2. Take a scoreboard snapshot (last is 21+ h old): did "Egg in French: oeuf" hold past 401/day,
   and the 2026-11-24 words episode (03:30 UTC run) gives the first rotated hour/language datapoint.
3. `gh run list --limit 30`: confirm the 03:30 words run published; check for failed produce/shorts runs.
4. Search Console (8/day): starship-flight-15, dutch-government, then tentongues rice/tea/bread/egg/salt.
5. Studio Reach for all channels via the account switcher; log impressions, CTR, stayed-to-watch.
6. Community post for the Escape Velocity Starship long (text ready in the 2026-11-23 19:25 entry).
7. Hub quick wins: `sameAs` with the five channel URLs in `organizationJsonLd()`
   (hub/src/lib/seo.ts); add `hub/public/llms.txt`; then items 10/25/29 in the article prompt.
8. Add the six owner playbook actions above to the to-do artifact (collection "todos").

### Measuring (this run's hypotheses)

- Six-block spine + first-40-words rule: longs published after ~2026-11-26 should show avg %
  viewed above the 16/12.5/10% baselines by ~2026-12-08; the `opening_names_actor_or_number`
  warning should stop appearing in produce logs.
- Search-phrase-first titles + claim-first hooks: Shorts published after ~2026-11-26, judged on
  views at 48 h against the channel medians (10/21/24/27) on 2026-12-08.
- Escapevelocity voice-pacing A/B: 48 h avg % viewed per video from 2026-12-01 (baselines:
  Shorts 38%, longs 10%).
- Ten Tongues hour-vs-language rotation: judge 2026-12-04 (unchanged).
- Quick vs standard Shorts: first quick explainer Shorts 2026-12-30 (unchanged).

### Before/after for the owner (plain words)

Before: titles and hooks often led with a clever phrase or a mood; long videos took a while to
reach the point; every channel's opening did its own thing. After: every video must name the
actor or the number in its first sentence and pay off the title inside fifteen seconds; titles
must start with the exact words people search; the same claim must appear in the title, the hook
card and the thumbnail; topics are picked for being new and unsaturated, with a stated "what
everyone else missed"; Escape Velocity reads its first line slower as an experiment. The rules
came from our own winners (the rice/tea/salt Shorts, the 342% freight Short), not from a course.
Nothing is measured yet: the first videos made under these rules go out around 2026-11-26 and
get judged on 2026-12-08.


## Task run: 2026-11-24 (failed-publication cleanup — blocked execution, honest report)

**Owner task:** count failed publications by platform/reason, quick-recover restorable instagram/facebook
rows, delete the rest, and stop `follow_youtube_to_reels` from leaving failed rows for unrestorable media.
**This session could not execute anything**: the permission system again blocked every Python
interpreter invocation (inventory, `pytest`), `sqlite3`, `git add`/`git commit`. Only read-only file
and git commands worked. No DB counts were taken, nothing was recovered, nothing was deleted,
nothing was committed. `scripts/tmp_failed_inventory.py` (leftover from an earlier attempt) was
deleted and replaced by a safer, complete script.

### Shipped to the working tree (uncommitted, untested)

- `scripts/clear_failed_publications.py`: report-only by default; `--recover` re-publishes once,
  via the existing retry path, only instagram/facebook rows whose YouTube copy is live and whose
  media `restore(..., deep=False)` can fetch (no slow artifact scan, one attempt each); then
  deletes every still-failed row. It deletes only `status='failed'` publication rows and detaches
  (never deletes) historical metrics/comments references, which would otherwise block the plain FK.
  **Next permissioned run: run it without flags first (report), then with `--recover`, and log
  the counts here.**
- `pipeline/publish/__init__.py` (`follow_youtube_to_reels`): a Short with no local file now always
  proves its media through `restore(deep=False)` before `publish_short` runs — previously a set
  `media_url` bypassed the check, `publish_short`'s Meta publishes failed on dead media, and each
  miss recorded failed instagram/facebook publication rows (the exact rows today's task is deleting).
  Misses skip quietly and are remembered once in `reels_follow_missing_<channel>`, as before.
- `tests/test_reels_follow_speed.py`: new regression test proving a dead-`media_url` Short leaves
  no failed publication row and is remembered in the missing setting.

### Next permissioned run must, in order

1. `PYTHON_DOTENV_DISABLED=1 .venv/bin/python -m pytest tests -q`; if green, commit
   `pipeline/publish/__init__.py`, `tests/test_reels_follow_speed.py`, `tests/test_short_long_link.py`,
   `scripts/clear_failed_publications.py` and this log (the working tree also carries a concurrent
   session's edits to ideate/script/shorts_daily/persona files — coordinate or leave them out).
2. Run the cleanup script (report first, then `--recover`), and record here: counts before,
   recovered per platform, deleted, failed remaining (target 0).


### Owner actions from the playbook (2026-11-24)

1. Thumbnail Test & Compare (item 14): in YouTube Studio, open each new long video, Thumbnail, Test & compare, upload two alternatives (Claude can render them on request). Studio picks the winner by watch time.
2. Home tab (item 16): Studio, Customisation, Layout: set a channel trailer for non-subscribers, a featured video for returning viewers, and sections for each topic playlist.
3. Channel descriptions (item 17): Studio, Customisation, Basic info: first sentence says what the channel is about in search words, then the upload cadence, then the hub and Instagram links.
4. Branding (item 18): upload the watermark, avatar and 2048x1152 banner from assets/brand/<key>/ in Studio, Customisation, Branding.
5. Community posts (items 19, 22): one opinionated post per long video (the myth it busts plus the link), pinned and refreshed; the browser loop can draft and post these when asked.
6. Monthly ask (item 21): one post a month asking viewers what to cover next, with a screenshot of a real result.
7. Off-site mentions (item 27): answer relevant Reddit or forum questions with the hub article when it genuinely helps; never spam.
8. Repurposing style (item 32): keep the current Shorts plus hub-article format unchanged for three months before judging it.
9. Rich results (item 23): run https://search.google.com/test/rich-results on one hub article and the home page.

PLAYBOOK COMPLETE (2026-11-24): all 35 items have a final status (applied, in place, owner or standing rule).
- 2026-11-24: playbook items 16-18 via the API (scripts/channel_profile.py): new About descriptions on all four channels (search words first, then schedule, then hub and Instagram links; Future Work had none), new-visitor trailers set (FW mX8MSCkWrbE, TW mTzhMe5JJPk, EV JhjYStQ7LOI, TT R4LnSOzp_iw, each the channel's best long video), watermarks set (HTTP 204). Remaining Studio-only: avatar upload, Home tab featured video for subscribers and playlist sections.
- 2026-11-24 (owner request): made the 6 private topic playlists public (FW 2, EV 3, TT Italian) and added Home tab playlist sections through the API: Future Work 2, Escape Velocity 3, Ten Tongues 6 (full episodes, Russian, Japanese, Urdu, Bengali, French). Trade Winds has no playlists yet (they are created when a matching long video uploads). New topic playlists are now created public. Hub structured data verified by a direct check (Organization sameAs 8; Article, Breadcrumb, Video, FAQ complete).
- 2026-11-24 (browser, owner request): the Home tab was switched OFF on all four channels, so trailers and sections were invisible. Turned it on, added a featured video for returning subscribers (FW 'Pilot or funded?', TW 'Rare Earths For Chips', EV 'When Will Humans Fly on Starship?', TT FRUIT episode), a Short videos row (FW, EV) or Popular videos row (TT), and published. Posted the monthly 'what should we cover next' Community post on all four channels. Still owner/Chrome: avatar upload and thumbnail Test & Compare need file upload (Claude in Chrome was not connected).
- 2026-11-24: 9 of the 17 backfilled thumbnails had unrelated stock backgrounds (Ferris wheel for Starship, pug for Google ads, candle, swing, amethyst). Replaced them with a branded card (pipeline.thumbnail.make_card_thumbnail: channel accent on dark, same text) and the backfill script now uses cards only. Production renders still use the video's own frames.
- 2026-11-24 (Chrome, owner request "do the next five"): thumbnail A/B tests (Studio, Thumbnail, menu, A/B Testing, "Thumbnail only") saved on the next five long videos, A = current thumbnail, B = a 2-3 word claim card from out/thumbs/ab/: E_c9M-SD2TY "ONE NUMBER DECIDES CUTS" (FW, public 11-25 06:00), zVQVg5QK_SA "GOLDMAN: AI LAYOFFS 2026" (FW, 11-27), ey6S36JUzRA "6 DIGITS SET YOUR TARIFF" (TW, 11-24 11:00), zGOfJSXBdFw "HORMUZ: WATCH THE INSURERS" (TW, 11-26), ghU0yN44Ns4 "DARK MATTER: THE PROOF" (EV, 11-26 16:00). Studio shows them "Ineligible: video is not public" while scheduled; check after ey6S36JUzRA goes public at 11:00 UTC whether the test starts on its own, and if not re-set it on the public video. Results within two weeks (Studio picks by watch time share). Fixed make_card_thumbnail: text wider than the frame now shrinks to fit (the Hormuz B card clipped the H in WATCH; the live card thumbnails were checked and none clip).
- 2026-11-24 11:05: ey6S36JUzRA went public and its thumbnail test switched from "Ineligible" to "Running" on its own, so tests saved on scheduled videos start at publish; the other four need no action. First per-video Community post published on Trade Winds (HS-code myth plus link; setting community_post_ey6S36JUzRA). YouTube's post menu offers no pin option, so the loop step posts without pinning.

### Round 4 (2026-11-24): openings, Ten Tongues search titles, Short-to-long links

**Long-video openings.** `scripts/retention_curves.py` (new, read-only) pulls Analytics retention curves. Only four long videos have enough views for a curve, and all four show the same shape: the steepest drop is between second 10 and 21 (-25 to -32% of the audience), exactly where the narration finishes restating the title and turns to background (unit conversions, dates, "the headlines say"). The best curve (FTC data pricing: 76% at 30 s, 65% at 60 s against 26-42% for the rest) is the only one that opens on the viewer's own stake ("The price on your screen..."). Change: the script prompt and the hook rewrite pass now require, within the first 45 spoken words, a second-person stake and a promise of what the video reveals later, with background moved after it; `opening_has_viewer_stake` logs a warning when the first 45 words never say "you/your". Judge: rerun retention_curves.py on videos published after 2026-11-25 once they have 15+ views; success is 30 s retention above 0.6.

**Ten Tongues.** Short titles were already search-shaped ("Rice in Russian: ris"). The spread is by language, not wording: Russian and Japanese Shorts reach 200-900 views, French, Portuguese and Bengali mostly 0-5. YouTube autocomplete for "how to say <word> in" lists Korean, Chinese, Japanese, German and Spanish first, and "<word> in <language> pronunciation" is a common completion. Changes: Short tags now include "how to say X in Y", "X in Y pronunciation" and "Y word for X"; channel.json `short_title_ab: true` gives even-numbered days the title "How to Say Rice in Russian (ris)" and odd days the control, all ten languages sharing the day's variant. Judge on 2026-12-08 (14 days, 7 days each side): median views per Short by variant, per language. Not done (owner decision): replace the weakest languages with Korean or German. The second Short format ("3 ways to say X") needs a schema and render change; deferred until the title test reads out.

**Short-to-long links.** Shorts descriptions already carry the long URL but sit behind "more". New `pipeline/publish/short_links.py`, run by sync: once a child Short and its parent are both public, the channel comments "Full video: <title> <url>" on the Short (Ten Tongues: "Hear the word in all ten languages: ..."), once per Short (setting `yt_link_comment_<id>` written before the call), 50 units each, at most 10 per sync, off with `short_link_comments_enabled` = false. The API cannot pin comments. The Studio-only "Related video" field (a tappable link on the Short) is set by the 6-hour loop in Chrome; first one set on rXC_rpOyaM4 -> UsX-KRHzk2Y. Judge: long-video views with traffic source "Shorts" in Studio after two weeks.
- 2026-11-24 (owner decision): German replaces Bengali in Ten Tongues from the next episode (Piper de_DE-thorsten-medium, CC0; tested locally). Bengali Shorts drew 0-5 views; German is among the top languages in "how to say <word> in" autocomplete. Korean was the first choice but has no commercial-clean voice yet (Piper ko_KR-kss is CC BY-NC-SA; MeloTTS Korean depends on kykim/bert-kor-base, whose README asks commercial users for an MOU). The Bengali playlist and its Home section keep the old episodes; a "German word of the day" playlist is created on the first German Short.

## Loop run: 2026-11-24 13:24 UTC

### Scoreboard (`data/scoreboard/2026-11-24T13.json`)

| channel | long n / median / best | short n / median / best |
|---|---|---|
| futurework | 13 / 9 / 27 | 43 / 9 / 92 |
| tradewinds | 12 / 0.5 / 59 | 43 / 21 / 265 |
| escapevelocity | 12 / 4 / 29 | 42 / 25 / 620 |
| tentongues | 7 / 3 / 31 | 74 / 24 / 922 |
| filmreview | 1 / 73 / 73 | 4 / 112.5 / 424 |

Best long: Frame and Argument 73 (0.7% of 10,000). Best Short: "Rice in Russian: ris" 922 (2.3% of 40,000). Nothing is within 40x of target. Since 07:39 the whole network gained under 100 views; the biggest movers were +16 (Heartland Short) and +11 (Salt in Hindi, Fruit in Mandarin). "Egg in French" did not hold: 124 views at 5 h, 133 at 26 h. Ten Tongues Shorts get one first-day push and then stall. Today's FRUIT episode and Shorts are up (Fruit in Mandarin 11 views in 5 h, the rest 0-2). Trade Winds "The Six-Digit Code That Decides Every Tariff" is public with 0 views at 0.2 days. Quick vs standard: still 0 quick explainer Shorts older than 48 h (7 standard, median 11), so no verdict yet. All workflow runs in the last 30 succeeded.

### Studio (browser pane, Escape Velocity, last 28 days)

- Long videos: 1.6K thumbnail impressions, **1.2% CTR**, average view 1:56, 97 views. Traffic: YouTube search 65%, suggested 19.6%, browse 9.3%. Its custom thumbnails are still rejected (unverified phone), so search results show auto-picked frames. Owner to-do added, priority 1: "Verify Escape Velocity's phone".
- Shorts: 3.3K views, 1.3K engaged, 39.9% stayed to watch (60.1% swiped away). Shorts feed 83.4%, search 14%.
- Other channels not read this run. The built-in pane only had Escape Velocity selected, and switching accounts there takes many clicks.

### Search terms (new `scripts/search_terms.py`, Analytics `insightTrafficSourceDetail`, 28 days)

Search brings in very few views (FW 15, TW 9, EV 65, TT 56), but the phrases are telling. Escape Velocity viewers searched for mission names: "artemis 14", "starship flight 15", "3i atlas", "asteroid 1998 ky26", "moon base". So the subject-first titles are matching real searches. The top Ten Tongues terms are native speakers asking **in their own language**: "hindi mein dudh kaise likhate hain" (10), "bangla cha" (7), "chai ko hindi mein kya bolate hain/kahate hain" (4), "dudh ko english mein kya bolate hain", "cómo se dice leche en inglés". Bengali drew 7 search views just as it was replaced by German; I left the owner's decision as it is, and the data is here if it gets revisited.

### Shipped (d206c6e)

- `pipeline/words.py` `short_tags`: Ten Tongues Short tags now include the native-language question shapes per language. Hindi gets "<word> ko hindi mein kya kehte hain", "hindi mein <roman> kaise likhte hain" and "<roman> ko english mein kya kehte hain". Urdu gets the same. Spanish, Portuguese, French, German and Italian get their "how do you say X in English" phrase plus "<word> in <language>". Every language also gets "<roman> in english", with accents stripped (dūdh -> dudh). Capped at YouTube's 15 tags. Test: `tests/test_words.py::test_short_tags_native_queries`. Suite 490 passed.
- `scripts/search_terms.py` (read-only), with its first output in `data/search_terms.json`.

### Browser

- Search Console (built-in pane, signed in): starship-flight-15 is **already indexed**. Requested indexing for dutch-government and the rice, tea, bread, salt, egg and fruit Ten Tongues articles. That is 8 requests: bread was sent twice because of a focus slip. The Search Console reports say indexed 11, discovered-not-indexed 19. Sitemap last read 2026-11-22. Next: /c/tentongues, milk, then the remaining discovered list.
- Claude in Chrome was not connected, so this run skipped the Community-post and "Related video" steps. No new FW/TW/EV long video went public since the last run apart from ey6S36JUzRA, which was already posted at 11:05.
- Owner to-do "Sign in to Google in Claude's browser pane again" is effectively resolved, since the pane is signed in, but I left it for the owner to tick.

### Measuring

- Native-language tags: Ten Tongues Shorts from the 2026-11-25 episode onward. Rerun `scripts/search_terms.py --channels tentongues --days 7` on 2026-12-02 and compare search views with this baseline (56 in 28 days, about 14 a week).
- Escape Velocity CTR: re-read the 1.2% in Studio once the owner verifies the phone and the thumbnails land.
- Unchanged: Ten Tongues title A/B and hour rotation (2026-12-04/08), quick vs standard Shorts (January), escapevelocity hook-pace A/B (from 2026-12-01).

### Round 5 (2026-11-24): the pictures did not match the story

Owner: content is not entertaining enough. Diagnosis from a frame grid (one frame every 3 s) of the Escape Velocity daily Short "Voyager 1 Went Silent, Then Saved Itself": not one frame showed Voyager, space or NASA. Viewers saw wildflowers, a bird, city skylines and a TV tower. Root causes in code: the daily-Short prompt asked for ONE "generic physical footage query" for the whole Short, child Shorts had one query each, the long-video shot list forbade names, countries and events, and when a query ran out the renderer retried with its first two words ("large radio" -> wildflowers). The hook title was 68 px white on translucent grey (barely readable), and each clip held for up to 9 s.

Changes:
- Shorts (child and daily) now carry an ordered `shots` list, one visual per 3-4 s of narration: a stock search for exactly what is being said, or `CARD: <words>` for a full-screen branded stat card (key numbers and names stock cannot show). `render.apply_shots` maps them to segments of 2.5-4 s (was 3-5 s of one repeated query). Older saved scripts without shots render as before.
- No more truncated two-word fallback queries; an exhausted slot gets the branded caption card instead of an off-topic clip.
- Escape Velocity: shot queries may name real spacecraft and missions (`nasa_hint`), and the NASA provider now also uses public-domain NASA photos with Ken Burns motion when no NASA video matches. Demo rebuild of the same Voyager Short: 9 of 10 slots came from NASA (Voyager team, mission control, launch, the spacecraft).
- Hook title: 92 px black on the channel accent (was 68 px white on grey). Stat cards: one drawtext per line, upper third (clear of the captions), accent colour.
- Long videos: shots 4-6.5 s (were 5-9 s).
- Prompts: entertainment rules. Shorts: a concrete image in every sentence, a twist at the midpoint, nothing skippable. Long videos: re-hook every chapter with an open question, alternate fact and scene, one moment of contrast per chapter, never two abstract sentences in a row.
Judge: Shorts average % viewed and swipe-away (Studio "stayed to watch") for Shorts published from 2026-11-25 against the previous 14 days, read on 2026-12-08.

### Round 5b (2026-11-24): charts, maps, sound, weekly retention review

- CHART and MAP shots (`pipeline/graphics.py`): scripts can ask for a bar chart of 2-6 numbers they state (`CHART: title | a=25%, b=100%`) or a map highlighting named countries (`MAP: Iran, Oman | Strait of Hormuz`, Natural Earth 1:110m, public domain, in assets/geo). Drawn in the channel accent with a slow push-in; portrait layouts keep bars and highlighted countries below the burned-caption zone. Undrawable specs fall back to a stat card. Long-video shot lists may use CARD/CHART/MAP for about one paragraph in four; Shorts up to four per Short. Gives Future Work and Trade Winds on-topic visuals where stock footage has nothing specific.
- Sound design (`pipeline/sfx.py`): synthesised whoosh into every cut on Shorts and into graphics on long videos, plus a low hit under every card, chart and map, mixed at -17 dB with a limiter. No sample library, so no licence question. The narration is no longer halved by amix normalisation (normalize=0).
- Weekly retention review (`pipeline/retention_review.py`, run from sync at most once a week per channel): for recent public videos with 15+ views it finds the steepest drop on the Analytics retention curve, stores the narration spoken there (estimated by word position) and the best-holding opening in `retention_lessons_<channel>`, and every new long-video, child-Short and daily-Short prompt includes them as measured examples to avoid and copy. No model calls.
Judge with round 5 on 2026-12-08.

## Loop run: 2026-11-25 05:41 UTC

### Scoreboard (`data/scoreboard/2026-11-25T05.json`)

| channel | long n / median / best | short n / median / best |
|---|---|---|
| futurework | 13 / 9 / 27 | 45 / 9 / 92 |
| tradewinds | 12 / 1 / 59 | 45 / 20 / 265 |
| escapevelocity | 12 / 5 / 29 | 45 / 27 / 620 |
| tentongues | 7 / 3 / 32 | 77 / 24 / 920 |
| filmreview | 2 / 38 / 76 | 5 / 91 / 421 |

Best long: Frame and Argument 76 (0.8% of 10,000). Best Short: "Rice in Russian: ris" 920 (2.3% of 40,000). The network barely moved in 16 h. Trade Winds "The Six-Digit Code That Decides Every Tariff" still has 0 views at 0.8 days. Best new Shorts in their first hours: EV "Cat's Head Nebula" 29 views at 0.4 d (72/day), "Maybe Don't Bring the Mars Rocks Home" 18 views. Quick vs standard: still no explainer Short under 30 s is public. Owner to-do: nothing newly ticked; Escape Velocity phone verification is still open.

Workflows: every run in the last 30 succeeded apart from the two `retry` runs and one `recap` run on 11-24 16:00, which other sessions dispatched. GitHub cron is running hours late: `words` (03:30 cron) fired at 14:10 on 11-24 and had not fired today by 05:41, and the 04:15 `sync` had not run either. Another session's uncommitted homelab slot-guard work in `.github/workflows/*` and `ops/` targets this, so I left it alone.

### Finding: Future Work's queue runs to 2027-01-02

The `compress_schedule.py` dry run (read-only) shows 81 scheduled YouTube uploads for Future Work, including **16 long videos**, with the last slot on 2027-01-02. Trade Winds has 42 (last slot 2026-12-11) and Escape Velocity 48 (2026-12-13). Long videos are the binding constraint because there are only three cron slots a week and each long brings four child Shorts. The banked stockpile added the surplus. Produce keeps adding three longs a week, so the Future Work queue never shrinks. As a result, every content change (rounds 4 and 5: viewer-stake openings, shot lists, stat cards, sound) reaches Future Work viewers about 5.5 weeks later, and topical news is weeks stale when it airs.

### Shipped

- **Backlog brake** (`pipeline/run_all.py` `backlog_full`, `pipeline/publish/__init__.py` `long_backlog_days`): a fresh `--publish` produce run is skipped (run status `skipped`, log "long-video backlog full") while the channel's last scheduled non-public long video is more than `max_long_backlog_days` days away (channel.json, default 14). Resume, rebuild, dry-run, bank and words runs are never braked. Setting `production_backlog_brake_enabled` = false turns it off. Current values: futurework 37.0 days (braked until about 2026-12-18), tradewinds 15.2 (about one day), escapevelocity 18.4 (about four days), tentongues 1.1 (words.yml is not affected). The brake spends no model calls on videos that would air in January, and when production resumes it picks topics about two weeks before they air instead of six. Tests: `tests/test_backlog_brake.py` (3). Suite 499 passed.
- Not done (needs a decision): drain Future Work faster by adding long-video days or raising `max_youtube_per_day`. Moving the queue costs 51 units per scheduled video (about 4,100 units for Future Work) and changes the channel's fixed calendar, which is part of keeping the channels distinct.

### Browser (Claude in Chrome)

- Community post on Future Work for E_c9M-SD2TY "One Number Decides Every Restructure", public at 06:00. The text covers the performance-review myth, then the span-of-control arithmetic from the script (10,000 workers: 4 reports per manager gives about 3,300 managers over seven layers; 10 reports gives about 1,100 over four), plus the link. Setting `community_post_E_c9M-SD2TY` written.
- "Related video" set on 15 child Shorts, chosen by views: Ten Tongues D-gBD5v9Qkg, SbnZAf0bvYY, NinMrHA1YjE, mVS8S_ct9a0, Zc6Z84C0bP8, qrDzSXo-n18, Dx-75j6QTFw, wV4fIk1FQj8, y4OW8a2YEE8, g91fB_jCOmU, J8qGA8FaJYU, Zz4QtFl6-GA, a2MH0q2Nz7w, and Future Work kqrLYTkqvsE, S9UL8Fq2h7g. Each Short links to its parent episode or long video, and `yt_related_set_<id>` is written for each. 106 eligible pairs remain. Method note: in Chrome, `computer type` fails inside the Studio picker ("Cannot access a chrome-extension:// URL of different extension"). Setting the search input's value plus input/Enter events in JS works, as does clicking the `[role=option]` whose aria-label starts with the parent title and then `#save`. The picker list only loads about 40 recent videos, so search is needed for older parents.
- Search Console indexing and the Studio Reach read were skipped this run (time). Next run: /c/tentongues, milk, and the discovered-not-indexed list.

### Measuring

- Backlog brake: re-run `compress_schedule.py` dry runs on each loop. Future Work's last long slot should stop moving later. Success means the first post-brake Future Work long publishes within 14 days of being produced.
- Related video: Studio "Shorts" traffic source into the linked long videos (TEA, MILK, SALT, RICE, EGG, COFFEE episodes) after 14 days, read on 2026-12-09.
- Unchanged: Ten Tongues title A/B and hour rotation (2026-12-04/08), native-language tags (2026-12-02), round 5 visuals (2026-12-08), quick vs standard Shorts (January).

## Loop run: 2026-11-25 07:23 UTC

### Scoreboard (`data/scoreboard/2026-11-25T07.json`)

| channel | long n / median / best | short n / median / best |
|---|---|---|
| futurework | 14 / 8.5 / 27 | 45 / 9 / 92 |
| tradewinds | 12 / 1 / 59 | 45 / 20 / 265 |
| escapevelocity | 12 / 5 / 29 | 45 / 27 / 620 |
| tentongues | 8 / 2.5 / 32 | 77 / 24 / 920 |
| filmreview | 2 / 38 / 76 | 5 / 91 / 421 |

Best long: Frame and Argument 76 (0.8% of 10,000). Best Short: "Rice in Russian: ris" 920 (2.3% of 40,000). Nothing moved in the 1.7 h since the last run. New uploads: FW "One Number Decides Every Restructure" (1 view at 0.2 d) and TT "APPLE in 10 languages" (0 views). Trade Winds "The Six-Digit Code" is still at 0 views after 0.8 days. Quick vs standard: no explainer Short under 30 s is older than 48 h yet (FW 5 standard, median 5; EV 2, median 10.5; TW 0), so no verdict. Owner to-do: nothing newly ticked.

Ten Tongues Shorts older than 48 h, median views by language: Russian 282 (n=6), Italian 118, Japanese 93, Bengali 45, Urdu 40, Hindi 36, Spanish 33, French 28, Mandarin 17, Portuguese 12. Russian leads clearly. Analytics country data for the Russian Shorts: RU 166, US 150, UZ 56, PH 51, TR 41. The views come from the Shorts feed, not search, so this is learner and Russian-speaker interest. That is not enough evidence to change the language list, which is an owner decision. Logged so it can be revisited.

Workflows: one `words` bank run failed at 06:36 with `DriveFull` ("Drive reserve reached; banking stopped (keep 5 GiB free)"). The 06:46 retry succeeded. This is bank territory, owned by another session, and I left it alone. Everything else in the last 30 runs succeeded.

### Finding: embedding off and view counts hidden on three channels

`videos.list` status, sampled across the 50 newest uploads per channel: Future Work 40 of 50, Trade Winds 50 of 50 and Escape Velocity 46 of 50 are `embeddable: false` and `publicStatsViewable: false`. Ten Tongues is 50 of 50 true. The upload body never set these fields, so each channel's Studio upload defaults applied. The impact: every hub article embeds its video (lite YouTube facade), and on these three channels those players cannot play. External embeds are blocked too, and the hidden view count removes social proof.

### Shipped (c0c0c2b)

- `pipeline/publish/youtube.py` `upload`: `status.embeddable` and `status.publicStatsViewable` are now always true. Test: `tests/test_youtube_upload_status.py`.
- `pipeline/publish/reschedule.py`: the publishAt update it already sends (51 units, part=status) now also sets both fields to true. Every scheduled video that `compress()` re-slots gets fixed at no extra quota cost. `tests/test_reschedule.py` asserts it. Suite 528 passed.
- Already-public videos stay as they are: about 136 videos at 51 units each would cost roughly 7,000 units through the API. Owner to-do added (priority 1, `yt-allow-embedding`): set the upload defaults and bulk-edit "Allow embedding" in Studio, free.

### Browser

- Claude in Chrome: "Related video" set on 15 child Shorts. Ten Tongues: yY1lIwFT5qA, UsaCkbq7t-k, AY9qHMT881w, YlurStgZ4o0, IWEJLF2rH0Q, 9C6Yfxl1lOQ, AYHv856nMS8, z-XYPlCH7qQ, PEkElzhlIwQ (all linked to FRUIT 1bwP3Fkk2-Y). Trade Winds: Lebb6CzRQ4o and 8WlRxnxU350 (linked to ey6S36JUzRA), tHNrVOxEURA (linked to UsX-KRHzk2Y). Escape Velocity: 1noTsFZ4Q-M and hm5scJ-jMqY (linked to YaFfHSER-Ss). Future Work: Ufu_OpUwisQ (linked to 0cHNl-pTq0Y). `yt_related_set_<id>` was written for all 15, and 91 eligible pairs remain. Method note: the picker lists only the **active Studio identity's** videos. Opening a Short's edit URL on another channel loads the page but leaves the picker empty, so switch first (avatar, Switch account) and check `ytcfg.get('CHANNEL_ID')`. Wait for `#save` to become disabled before navigating away, or a "Leave site?" dialog blocks the next page.
- Community post: no new FW/TW/EV long went public since 05:41, apart from E_c9M-SD2TY, which already has its post.
- Search Console: the built-in pane is signed out of Google again, so no indexing this run. The existing to-do `browser-google-signin-2` covers it. Queue: milk, coffee, apple, starship-ship-42, /c/tentongues, layoffs-fell, china-busan, october-jobs.

### Measuring

- Embedding: re-run the status sample on the next run. New uploads and re-slotted videos should show true. Hub embed plays (`hub_events`) on FW/TW/EV articles from 2026-11-26.
- Unchanged: native-language tags (2026-12-02), Ten Tongues title A/B and hour rotation (2026-12-04/08), round 5 visuals (2026-12-08), Related video (2026-12-09), backlog brake (each run), quick vs standard Shorts (January).

## 2026-11-25 — Motion round: Remotion animation, channel fonts, word-highlight captions

Why: content was judged not entertaining enough. Stock footage alone repeats, and the 10-21 s retention dip sits on plain footage stretches.

Shipped (code by LunaRoute GLM 5.3 headless, reviewed and fixed by me):
- `motion/` Remotion 4.0.547 project: Chart, Map, KineticText, Timeline, Scale, Orbit, WordReveal compositions; `pipeline/remotion.py` wrapper (self-installs with `npm ci` on runners, bundles once per process).
- Typed shot plan in `pipeline/render.py`: every segment is footage | chart | map | diagram | text | presenter. `presenter` is a stub for the owner's voice/avatar clone (`_presenter_slot`). Data comes only from the script's own facts.
- Per-channel switch `style.motion` (default false in channel.json); `--motion` forces it for one run. Any Remotion failure falls back to the Pillow graphic for that segment.
- Fonts (owner-approved, OFL, `assets/fonts/ofl`): FW Montserrat Black/ExtraBold, TW Anton/Oswald Bold, EV Bebas Neue/Exo 2 Black, TT Poppins ExtraBold. Used in captions, hook titles, cards, charts, thumbnails and the Remotion compositions.
- Captions: ASS file from the TTS word timings, 2-3 words per chunk, white with a black outline, the spoken word in the channel accent, chunks narrower than 88 % of the frame so long words never crop.
- Fixes found on the samples: mixed timebases in the concat (picture ran 55 s against 40.6 s of narration on explainers, 50 s against 33 s on Ten Tongues) are now normalised (`render._uniform`, also used by `words._segment_clips`).
- `run_all --now` / `words --now`: owner one-off that publishes public immediately and skips the backlog brake; `mark_published_now` records publish_at as the upload time.

Samples (motion/out/samples, not committed): FW 40.8 s, TW 42.9 s, EV 36.7 s, TT 32.3 s, picture and audio in sync.

Measuring: one animated long video per channel published immediately on 2026-11-25. Compare 48 h views and the 10-30 s retention against the previous five long videos per channel on 2026-11-28 (`scripts/retention_curves.py`). If retention at 30 s is not better, keep motion for Shorts only.

## Loop run: 2026-11-25 19:22 UTC

### Scoreboard (`data/scoreboard/2026-11-25T19.json`, Frame and Argument only)

Every main-channel read returned `quotaExceeded` (403). The latest full measurement is still `data/scoreboard/2026-11-25T13.json`:

| channel | long n / median / best | short n / median / best |
|---|---|---|
| futurework | 16 / 7.5 / 27 | 47 / 9 / 92 |
| tradewinds | 12 / 1 / 59 | 48 / 17 / 265 |
| escapevelocity | 12 / 5.5 / 29 | 48 / 26.5 / 620 |
| tentongues | – / 2.5 / 34 | – / 24 / 920 |
| filmreview (19:22) | 2 / 40 / 77 | 6 / 66 / 421 |

Best long: Frame and Argument 77 (0.8% of 10,000). Best Short: "Rice in Russian: ris" 920 (2.3% of 40,000). Neither moved measurably today. Quick vs standard, explainer Shorts older than 48 h at 13:25: 0 under 30 s, 7 standard (median 5), 118 other (median 17.5). No verdict. The owner to-do page scoreboard was left at 13:25: a refresh would only show Frame and Argument. Owner to-do: nothing newly ticked.

### Finding: quota gone by 19:22 UTC

`quota_log` 2026-11-25 shows 9,000 units / 64 uploads, so the ledger is at its cap (10,000 minus the 1,000 read reserve). Google still refused reads, which means at least 1,000 units went outside the ledger. Timeline: a release burst between 08:10 and 09:36 put up 64 uploads (FW 25, TW 20, EV 10, TT 9). Thumbnails, playlists, description links and re-slots against those uploads filled the ledgered 9,000. Six or more syncs ran today (12:15, 14:12, 14:45, 16:38, 17:08, 18:15). Each one's stats, analytics and `commentThreads.list` reads are not ledgered. Sync was re-reading the comment threads of every video with at least one comment on every run, even when the count had not changed. From the quota exhaustion until the 08:00 UTC reset, comment reads, reconciliation, the scoreboard and the related-link comments all fail.

### Shipped

- `pipeline/sync.py` `comments_grew`: comment threads are re-read only when the video's public comment count rose since the previous metrics row (or there is no row yet). A drop in the count, from deletions, does not trigger a read. Test: `tests/test_sync_comments.py`. Suite 576 passed.

### Browser

- Claude in Chrome is not connected, so I skipped the Community posts for Trade Winds di3sENUcTbA ("Why Beans Enter Cheap and Chocolate Does Not", public 18:00) and Escape Velocity QbB3ChEuyH0 ("3 Rungs Measure the Universe", public 15:31). FW tGSs7AWY4UA already has its post. Both are due next run. Draft facts from the scripts: cocoa beans often enter at zero duty while finished chocolate can face close to ten percent; parallax uses Earth's orbit, about 300 million km across, and Gaia has charted more than a billion stars.
- Related video: skipped (Chrome). 45 `yt_related_set_` settings exist.
- Search Console: the built-in pane is still signed out of Google. The open to-do `browser-google-signin-2` covers it.

### Measuring

- Quota: the next `quota_log` day should end without Google 403s on reads while the ledger is below 9,000. If 403s continue, the next suspects are stats/analytics in frequent syncs and recap/other-session scripts.
- Unchanged: motion longs (2026-11-28), native-language tags (2026-12-02), Ten Tongues title A/B and hour rotation (2026-12-04/08), round 5 visuals (2026-12-08), Related video (2026-12-09), backlog brake (each run), quick vs standard Shorts (January).

## Loop run: 2026-11-30 05:56 UTC

### Scoreboard (`data/scoreboard/2026-11-30T05.json`)

| channel | long n / median / best | short n / median / best |
|---|---|---|
| futurework | 18 / 7 / 27 | 62 / 7 / 92 |
| tradewinds | 15 / 1 / 59 | 66 / 7 / 265 |
| escapevelocity | 14 / 6.5 / 30 | 61 / 24 / 620 |
| tentongues | 12 / 2.5 / 35 | 108 / 22 / 921 |
| filmreview | 2 / 45 / 84 | 7 / 40 / 428 |

Best long: Frame and Argument 84 (0.8% of 10,000). Best Short: "Rice in Russian: ris" 921 (2.3% of 40,000). No progress toward target since 11-25. The 13 long videos published 11-24 to 11-29 have 0-6 views each at 0.5-6 days; long videos get essentially no distribution on any channel.

Age-matched Shorts (2-5 days old) are worse than a week ago: FW median 4 (was 7), TW 3 (was 22.5), EV 16.5 (was 40). Ten Tongues 2-5-day Shorts median 14; "Name in Japanese: namae" 161 is the only standout. Title A/B "How to Say Banana in X (y)" (13, 24, 4, 33) vs "Apple in X: y" (1-24): no visible difference at n=4. Motion longs verdict (due 11-28): not measurable, all four motion-era longs have 0-1 views, so there is no retention curve to compare. Quick vs standard: still 0 explainer Shorts under 30 s, so no verdict. Owner to-do: no newly ticked items.

### Finding: Supabase project restricted since about 23:00 UTC 2026-11-29

Every database and Storage call returns 402 "Service for this project is restricted ... exceed_cached_egress_quota, exceed_egress_quota, exceed_storage_size_quota". Since then sync (00:15), engage (00:45) and words (03:30) have failed. `bank.yml` runs complete "success" in about 30 s while the job hits the 402, and its `chain` job then re-dispatches itself, about 80 runs an hour (around 400 so far). Bank workflows are another session's territory, so I left them alone and put an optional disable in the owner to-do. While the restriction lasts: no uploads, queue drains, comments, stats, settings writes or Reels.

Root cause (storage): `meta.public_url_for` copies every produced Short into the public `media` bucket (`media/media-YYYYMMDD/`) and nothing ever deletes it. Egress comes from the same copies (Instagram fetches, fresh-runner restores) plus `youtube-queue` drains (64 uploads in the 11-25 release burst). This is the second time: `_stale_media_url` (469c73f) exists because the project was already moved once.

### Shipped (72a7f60)

- `pipeline/publish/media_prune.py`, run from sync after the Reels follow-up: it deletes a Short's `media` copy once its YouTube upload is live and public for more than `media_keep_days` (default 9 = Reels window + 2) and no Instagram/Facebook publication is still queued or pending, then clears `content.media_url`. Only URLs on the current project are touched. Settings: `media_prune_enabled` (default true), `media_prune_max_per_run` (200). The step never raises. Tests: `tests/test_media_prune.py` (3). I also fixed a stale assertion in `tests/test_stockpile.py` (bank max-parallel is 3 per AGENTS.md). Suite 579 passed.
- It cannot run until the restriction lifts. The first sync after that should remove most of the bucket.
- Owner to-do added (priority 1, `supabase-restricted-1130`): check Usage, decide on Pro versus waiting for the cycle reset, delete old `media/` folders now (storage is averaged over the cycle), and optionally disable `bank` until the restriction lifts.

### Browser

- Community posts: skipped. The `community_post_<id>` settings cannot be read while the DB is down, so I cannot prove a video has no post yet. These are owed once it is back, if they have no post: TW di3sENUcTbA, BEgh_bwJqDY, Rk2kWGIDTE4; EV QbB3ChEuyH0, ghU0yN44Ns4; FW 3dJdlRfY5o8, rePcKDIhdzs.
- Related video: skipped for the same reason (the `yt_related_set_` settings are unreadable).
- Search Console: the built-in pane is still signed out of Google (open to-do `browser-google-signin-2`).

### Measuring

- Restriction: the next run checks whether DB calls succeed. After that, the first sync's "media prune" log line gives the objects removed, and Usage > Storage size should fall over the next cycle.
- Unchanged: native-language tags (2026-12-02), Ten Tongues title A/B and hour rotation (2026-12-04/08), round 5 visuals (2026-12-08), Related video (2026-12-09), quick vs standard Shorts (January).

## Loop run: 2026-11-30 07:23 UTC

### Scoreboard (`data/scoreboard/2026-11-30T07.json`)

| channel | long n / median / best | short n / median / best |
|---|---|---|
| futurework | 19 / 6 / 27 | 62 / 7 / 92 |
| tradewinds | 15 / 1 / 59 | 66 / 7 / 265 |
| escapevelocity | 14 / 6.5 / 30 | 61 / 24 / 620 |
| tentongues | 13 / 2 / 35 | 108 / 22 / 921 |
| filmreview | 2 / 45 / 84 | 7 / 40 / 428 |

Best long: Frame and Argument 84 (0.8% of 10,000). Best Short: "Rice in Russian: ris" 921 (2.3% of 40,000). Nothing has moved since 05:56. New public since then: FW long zVQVg5QK_SA (1 view at 0.2 d) and Ten Tongues MOON (0 views). Both were uploaded before the outage and went public on their scheduled `publishAt`. Owner to-do: no newly ticked items. The scoreboard doc was updated.

Supabase is still restricted: REST returns 402 at 07:25. `bank` is still chaining about one run every 40 s.

### Finding: Ten Tongues Shorts by language (public, older than 48 h)

| language | n | median | best |
|---|---|---|---|
| Russian | 9 | 115 | 921 |
| Italian | 8 | 63 | 188 |
| Urdu | 10 | 55.5 | 136 |
| Japanese | 11 | 48 | 462 |
| French | 10 | 26 | 150 |
| Hindi | 11 | 24 | 131 |
| Bengali (dropped 11-24) | 9 | 19 | 111 |
| Spanish | 11 | 16 | 134 |
| Mandarin | 11 | 12 | 232 |
| Portuguese | 9 | 11 | 389 |

Russian is about 5x the network median and holds that position across words, not on one outlier. Spanish, Mandarin and Portuguese have the most search demand, but they sit at the bottom, likely because competition there is far higher. There is no change yet: the hour rotation (judged 2026-12-08) is still running and would confound the result. If the order holds on 12-08 with n of at least 14, test a second Russian-family Short (Ukrainian, if a licence-clean voice exists) in place of the weakest language. By length, Ten Tongues Shorts under 30 s have a median of 30 (n 26), against 19.5 for 30-35 s (n 66). That points the same way as quick Shorts for explainers.

### Browser (Claude in Chrome, signed in)

Community posts were published for all eight long videos that had none. I checked each channel's Posts tab first, so none is a duplicate. The text follows the standing format, with facts taken from each video's description or script.
- TW: di3sENUcTbA, BEgh_bwJqDY, Rk2kWGIDTE4
- EV: QbB3ChEuyH0, ghU0yN44Ns4
- FW: 3dJdlRfY5o8, rePcKDIhdzs, zVQVg5QK_SA

The `community_post_<id>` settings cannot be written while the DB is down. This list is the record: the next run should write these eight settings once the DB is back.

Related video: skipped. Parent/child pairs and the `yt_related_set_` settings both live in the DB.

### Shipped

No code this run. The pipeline cannot publish, sync or write settings until the Supabase restriction lifts (owner to-do `supabase-restricted-1130`, priority 1). The media prune from 72a7f60 is waiting on the first sync after that.

### Measuring

- Restriction lift, then media prune count (next run).
- Unchanged: native-language tags (2026-12-02), Ten Tongues title A/B and hour rotation plus the language table above (2026-12-04/08), round 5 visuals (2026-12-08), Related video (2026-12-09), quick vs standard Shorts (January).

## 2026-11-30 (round 8): media off Supabase Storage

### Change

The 402 restriction (yesterday's finding) is a storage problem, so the pipeline stops storing
files in Supabase Storage entirely instead of waiting for the cycle reset. Database rows stay in
Supabase; every video/image file the pipeline needs to keep now lives on the home-server store
(`pipeline/homelab_store.py`, Tailscale + SSH, the same store the stockpile already uses; 287 GB
with a 20 GiB floor). No new paid service.

- Instagram Reels publish through the resumable upload API from the local file (`POST /{ig_user}/media`
  with `upload_type=resumable`, file bytes to `rupload.facebook.com/ig-api-upload/v21.0/{container_id}`,
  then the existing wait + `media_publish`). No public URL is fetched by Instagram anymore, so the
  public `media` bucket is not needed for Reels and no egress is spent on fetches.
- Durable references are `homelab:<key>` in the existing columns: Short copies under
  `media/<YYYYMMDD>/<file>` (`content.media_url`), queued YouTube files under
  `youtube-queue/<content id>/<file>` (`publications.media_key`/`thumbnail_key`), pending thumbnails
  under `thumbs/<video id>.jpg`. Restore paths still accept legacy release-asset URLs; retired
  Supabase bucket keys count as missing media so the usual artifact/rebuild fallbacks apply. No size
  cap on queue files (the 45 MB Supabase object limit is gone), so neither the release-asset
  checkpoint nor its `contents: write` reason remains for new media.
- Workflows that read or write those files (produce, shorts, sync, words, recap, retry) join the
  tailnet and write the SSH key like bank.yml, gated on `vars.STOCKPILE_BACKEND == 'homelab'`; the
  store being unreachable fails uploads loudly with no Storage fallback.
- `media_prune` (yesterday) is repointed at the homelab store with the same settings and eligibility:
  a Short's copy is deleted once its YouTube is public past `media_keep_days` and no Reels are still
  queued or pending. Its settings and semantics are unchanged.

### Measuring

- After the restriction lifts: first sync's "media prune" log line, Supabase Usage > Storage size
  over the next cycle, and the `exceed_*_quota` errors disappearing from sync/engage/words runs.
- Owner to-do while the restriction lasts: delete the old `media/` and `youtube-queue/` folders in
  the Supabase dashboard (storage is cycle-averaged); the code no longer reads either bucket.

## Loop run: 2026-11-30 14:00 UTC (LunaRoute, headless)

### Scoreboard (`data/scoreboard/2026-11-30T13.json`)

| channel | long n / median / best | short n / median / best |
|---|---|---|
| futurework | 19 / 6 / 27 | 63 / 7 / 92 |
| tradewinds | 15 / 1 / 59 | 66 / 7 / 265 |
| escapevelocity | 14 / 6.5 / 30 | 61 / 24 / 620 |
| tentongues | 13 / 2 / 35 | 113 / 20 / 921 |
| filmreview | 2 / 45 / 84 | 7 / 40 / 428 |

Best long: Frame and Argument 84 (0.8% of 10,000). Best Short: "Rice in Russian: ris" 921
(2.3% of 40,000). Medians have not moved since 05:56. The Supabase restriction lifted at
about 12:18 UTC (sync runs are back to 11-12 min with 200 OKs; the last 402 was at 10:40).

### Incident found and fixed: every new YouTube upload was failing (e1dab89)

`scp` in OpenSSH 9+ SFTP mode creates no intermediate directories. The home-server store
root only contained `Faceless Stockpile/` and `recap/`, so since the Storage move (c1477c9)
every first write to a fresh `youtube-queue/<id>/` or `media/<YYYYMMDD>/` path died with
`dest open ...: No such file or directory`. That broke, silently, three things at once:
queue transitions on quota, the pre-upload media checkpoint in `_youtube_publish`, and the
Short durable copy. 17 YouTube publications failed between 11:08 and 12:47 UTC today
(1 wind long + 8 wind Shorts + 5 hera Shorts from today, plus 3 rows that were already
failed from before the Storage move), the words run uploaded nothing to YouTube, and no
fresh runner could have drained a queue. Banking worked only because `folder()`
mkdirs the bundle path first.

- Fix: `homelab_store._copy` now `mkdir -p`s the remote parent before scp (the local branch
  always did). Verified against the real store: put/get/delete round trip on a fresh nested
  key. Tests: `tests/test_media_store.py` (2 new).
- Recovery: retried all 14 of today's failed rows locally (`python -m pipeline.retry`); 13
  uploaded and are `live` with real video ids (e.g. wind-short-05 bzOoEFuMAXA, hera
  pu3H0A3_-_Q). The one retry that failed (futurework-2026-11-18) is a pre-existing
  Supabase-era `StorageApiError` row, not today's bug: its artifacts expired days ago, so it
  needs `--rebuild` or a kill decision from the owner. The other two pre-existing rows
  (tradewinds 11-17 free-trade, escapevelocity 11-17 pulsars) were left untouched for the
  same owner decision.
- `.env.example` now documents `HOMELAB_SSH_KEY_FILE` for local runs (pipeline.common loads
  .env; without it local retries die on `Permission denied (publickey)`).

### Shipped this run

- `e1dab89` homelab scp mkdir fix + tests (incident above).
- `e586ac2` `.env.example` documents the local SSH key path.
- `3b67f62` Ten Tongues picks its next word by YouTube autocomplete demand, not file order.
  Evidence: Russian Shorts hold 5x the network median with identical retention (40% vs 41%
  viewed), so the gap is reach; autocomplete shows "hello in russian" at 10/10 completions
  in all ten languages while the words actually being released (fire 78, earth 43, sea 55)
  sit far below. `scripts/word_demand.py` scores the inventory once (keyless, no model
  calls) and `pick_word` prefers the highest-demand unused word.
- `2759964` the scored inventory: 292/292 words, 2,920 autocomplete queries (two timed out
  and scored 0, the designed soft-fail). Top unused words: speak, learn, hello, new, good,
  easy, music (all 100). Against the live used-words state the next pick changes from
  "fire" to "speak". The first demand-picked episode goes out on 2026-12-01.
- `91f294b` optimize.yml apt retry loop: the daily title-swap optimizer has been dead since
  11-28 (both runs failed at `apt-get install ffmpeg` on a stale index; every other workflow
  already had update + --fix-missing + 4 retries). Needs a dispatch or the 09:30 cron to
  confirm; `gh workflow run optimize.yml` requires owner approval from here.

### Measuring

- First words run after the scored words.json ships: does a demand-picked word (hello-class,
  10/10 completions) beat the ~20-median for its cohort within 48 h? Judge from 2026-12-02.
- Next sync after this run: no `youtube-queue: no local file restored` lines for new content;
  14 recovered rows drain on their scheduled slots (12-02 for wind).
- Optimize workflow green again from 09:30 UTC 12-01 (or when the owner dispatches it).
- Unchanged: native-language tags (2026-12-02), Ten Tongues title A/B and hour rotation
  (2026-12-04/08), round 5 visuals (2026-12-08), Related video (2026-12-09), quick vs
  standard Shorts (January). Hook-title verdict on longs: not measurable - post-hook n=10
  has median 6.5% vs 13.5% pre, but the distribution overlaps and every sample has <30
  views, so the median is noise. Retention rows (n=4) still only re-confirm the first
  10-20 s loses ~25-30%.

### Owner to-do (ArtifactData unavailable in this headless run; carry to the to-do artifact)

1. **Instagram refresh is now failing on all four accounts** (priority 1). Sync log 12:19
   UTC: escapevelocity and tradewinds "needs to complete a checkpoint"; futurework and
   tentongues "'ig_refresh_access_token' grant type not supported" (flagged in AGENTS.md on
   day 1, re-check was due 2026-11-05). Tokens expire 2026-12-28 - without new long-lived
   tokens, Reels publishing dies for every channel before year end. Steps: complete the two
   checkpoints in the Instagram app, then regenerate one long-lived token per account in
   Graph API Explorer and update `IG_ACCESS_TOKEN_<KEY>` + Actions secrets.
2. Dispatch `gh workflow run optimize.yml` (priority 2) to confirm the apt fix before
   tomorrow's cron, or let the 09:30 cron prove it.
3. Decide on the three pre-existing failed YouTube rows with unrecoverable media
   (futurework-2026-11-18 ransom-note, tradewinds-2026-11-17 free-trade, escapevelocity
   2026-11-17 pulsars; priority 3): re-render with `--resume <id> --rebuild` (script
   regeneration cost) or kill the rows. They have been failed since before the Storage move.

### Skipped in this headless run

- ArtifactData scoreboard update and todos read (steps 5-6): no ArtifactData here; the
  scoreboard table above is the record for the next session to sync.
- Search Console indexing, Studio analytics reading, Community posts, Related video links
  (step 9): need the browser; Chrome steps left for the owner's Claude session. No new long
  video went public since the last run's posts anyway (zVQVg5QK_SA already has one).

## Loop run: 2026-11-30 15:55 UTC (LunaRoute, headless)

### Scoreboard (`data/scoreboard/2026-11-30T15.json`)

| channel | long n / median / best | short n / median / best |
|---|---|---|
| futurework | 19 / 6 / 27 | 63 / 7 / 92 |
| tradewinds | 15 / 1 / 59 | 66 / 7 / 265 |
| escapevelocity | 14 / 6.5 / 30 | 61 / 24 / 620 |
| tentongues | 14 / 2.5 / 35 | 114 / 20.5 / 921 |
| filmreview | 2 / 45 / 84 | 7 / 40 / 428 |

Best long: Frame and Argument 84 (0.8% of 10,000). Best Short: "Rice in Russian: ris" 921
(2.3% of 40,000). Medians barely moved since 13:16; the only sizeable gains in 2 h were Ten
Tongues: Moon-in-Russian +48 to 108 views (0.2 d) and Always-in-Japanese +23 to 79 (Russian
again leads its day; the language table from 07:23 stands). New since the last snapshot: the
COFFEE long (8 views) and its Japanese Short. Nothing is within 40x of target.

### Incident found and fixed: the bank workflow has been self-dispatching a no-op run every minute for 11 days (b15f25e)

`bank.yml`'s chain job (`if: always() && (schedule || inputs.chained)`) never checked the gate
output, so once one chained run started, the loop never ended: since 2026-11-18 22:32 UTC about
4,000 workflow runs (up to ~81/hour, four jobs each) churned with the gate closed - every bank
job skipped all gated steps while `chain` fired the next dispatch. It buried real runs in the
Actions list and wasted runner minutes since at least 11-26 (61+200+300+300+264 runs/day).
Counts by day: 11-22 8, 11-23 224, 11-24 0, 11-25 4, 11-26 925, 11-27 707, 11-28 32,
11-29 119, 11-30 1,081+.

- Fix: the chain now requires `needs.bank.outputs.gate == 'true'` (the bank job exports the
  gate step's result). Verified live: run 46455464018 (first on b15f25e) completed with
  `chain` skipped and no successor dispatched - the first quiet minute since 11-18. Banking
  still chains back-to-back while `bank_mode_enabled` is on; the hourly cron remains as
  fallback either way.
- Not changed: the gate itself, `bank_mode_enabled` (still false), the bank/stockpile
  semantics (AGENTS.md hard rule).

### Shipped this run

- `b15f25e` (1) the bank chain fix above; (2) `sync` reaps run rows still `running` after 6 h
  as failed (produce jobs time out at 180 min, words at 150; the Supabase-402 words row from
  11:01 today and several 11-25 bank corpses were sitting in `running` forever - 39 rows at
  count, two dating to October/November 18); unknown-age rows are left alone; (3) daily
  Shorts now carry the autocomplete search-phrase block (`search_block`) that long videos
  have had since 2026-11-23, and queued topics keep their `source_headline` for the lookup;
  (4) `release_banked` skips empty content updates (latent sqlite `update content set where`
  crash). Tests: `tests/test_stale_runs.py` (2), `tests/test_daily_search_demand.py` (3);
  full suite 582 passed, 10 pre-existing failures unchanged (missing node locally for
  Remotion/render/retry tests; they pass on runners).
- Evidence for (3): recent daily Short titles score 0-4 on autocomplete demand
  ("Ofgem sets April bills in late February" -> no phrase; the same subject phrased as
  "energy price cap" scores 25 with completions "energy price cap explained/uk"). The block
  asks the model to use real phrasing near the start of the title without bending facts.

### Measuring

- Daily Shorts with search-shaped titles vs the pre-change baseline (7-day rolling median
  views per daily Short, per channel): judge 2026-12-07, n>=7 per channel. Baselines
  (48 h+): futurework 63 shorts median 7, tradewinds 66 median 7, escapevelocity 61 median 24.
- Bank loop stays stopped: no new bank runs after 15:53:16 UTC; the hourly cron (45 * * * *)
  should now produce at most one gated no-op per hour.
- Next sync reaps the 39 stale rows; Ten Tongues fill-gap unblocked if a future words run
  crashes again.
- Unchanged: native-language tags (2026-12-02), Ten Tongues title A/B and hour rotation
  (2026-12-04/08), round 5 visuals (2026-12-08), Related video (2026-12-09), quick vs
  standard Shorts (January), demand-picked words first episode public 2026-12-01 (judge
  2026-12-02). A-side note: mature "How to Say" shorts now n 10 median 12.5 vs B n 96
  median 23.5 - B leads but the hour rotation confound runs to 12-08, so no change yet.

### Owner to-do (ArtifactData unavailable headless; carry these to the to-do artifact)

1. **Instagram refresh failing on all four accounts** (carried from 14:00, priority 1).
   Tokens expire 2026-12-28; without regeneration Reels publishing dies on every channel.
2. Dispatch `gh workflow run optimize.yml` (priority 2) or let the 09:30 cron on 12-01 prove
   the apt fix (91f294b, still unverified - the 09:30 failure today predates the fix).
3. Decide on the three legacy failed YouTube rows (priority 3; carried): re-render with
   `--resume <id> --rebuild` or kill. The 12:18 sync burned each channel's release ledger
   retrying them once more pre-fix.
4. New: the bank loop's ~4,000 runs (11-18 to 11-30) can be purged from the Actions list if
   the UI ever becomes unusable; no data loss either way (they did nothing).

### Skipped in this headless run

- ArtifactData scoreboard update and todos read (steps 5-6): no ArtifactData here; the
  scoreboard table above is the record for the next session to sync.
- Browser steps (Search Console indexing, Studio analytics, Community posts, Related video):
  no browser in this run. No new long video went public since the last run's posts
  (zVQVg5QK_SA already has one; COFFEE went public after this run's scoreboard pull).

## Loop run: 2026-12-01 08:00 UTC (LunaRoute, headless)

### Scoreboard (`data/scoreboard/2026-12-01T09.json`, pulled 07:08 UTC)

| channel | long n / median / best | short n / median / best |
|---|---|---|
| futurework | 19 / 7 / 27 | 64 / 7.0 / 92 |
| tradewinds | 15 / 1 / 59 | 67 / 6 / 265 |
| escapevelocity | 15 / 7 / 31 | 63 / 24 / 620 |
| tentongues | 15 / 2 / 35 | 114 / 22.5 / 924 |
| filmreview | 2 / 46.5 / 87 | 7 / 40 / 428 |

Best long: Frame and Argument 87 (0.9% of 10,000). Best Short: "Rice in Russian: ris" 924
(2.3% of 40,000). vs 15:55 yesterday: tentongues short median +2 to 22.5, filmreview long
best 84->87, escapevelocity long best 30->31; nothing else moved. Biggest single mover:
"How to Say Moon in Japanese (tsuki)" 8 -> 110 views in 2 h (0.7 d old, 154/day - the A-side
"How to Say" title on the first demand-scored word day; too early to call, the Japanese
language effect dominates). Nothing is within 43x of target.

### The demand-picked words are being wasted by a card-rendering bug (found and fixed)

Both demand-100 words picked by yesterday's scoring shipped and both failed QA the same way
(runs 1964/1965): the model's Mandarin `cultural_note` legitimately quotes native characters
("...traditional characters: 學習." / "...you often hear jiǎng, 讲, for speak"), and the
remember-it card renders cultural notes with the **Latin** font - those characters drew as
tofu boxes, a blocking unreadable-text finding. The same bug took out two of the ten "fire"
Shorts on 11-30 ("Japanese uses the same kanji □ as Mandarin"). Root cause: `render_card`
trusts the line's declared script and never checks the text.

- `aa5f60f`: `cards.script_of`/`cards.runs` map text to its real script by Unicode range;
  mixed-script lines draw each run with its own covering font, measured with the same fonts
  (`_runs_width`) so wrapping matches drawing. Tofu is now impossible for any script the
  workflow fonts cover, whatever the model writes.
- The two failed episodes are `qa_failed` with their paid episodes checkpointed in
  `qa_notes.words_episode`; `gh workflow run words.yml -f resume_id=tentongues-2026-12-01-learn`
  (and `-speak`) re-renders them with no model call. Dispatch needs owner approval from this
  session - see to-do. Today's slot is already covered (STAR is public), so this is
  not urgent.

### Second render bug: the stat-card zoom cropped text off the frame (found and fixed)

The tradewinds bank leg failed QA on "On-screen narration caption ... cut off at the frame
edge, with letters missing" (run 1968). Traced it: `_background_card`'s zoompan ramped
z = 1 + 0.025*on/30 where `on` is a **running** counter (d=1) - the rate is per second of
*clip*, unbounded. A 9 s CARD slot hit z=1.225, cropping visible input to 1567px;
"CARD: WHO PAYS" at size 320 measured 1763px, so its letters were physically cut. QA was
right to block; the caption was real.

- `389c188`: the zoom is now the bounded breathing pattern `1.025+0.025*sin(on/19)`
  (1.0..1.05, the `card_clip` precedent): every frame still moves, so the freeze detector
  stays quiet (verified on real 6 s and 9 s renders - `freeze_segments` empty), and the
  widest big-card line is now capped to 94% of the visible width at z_max, measured with
  PIL before render.
- Note for the bank: the in-flight chained run (46595423172, started 07:04) predates the fix
  and may block the same way; the next chained bank run renders with the fix.

### Third fix: the Ten Tongues tagline ran off portrait cards (found and fixed)

The other blocking finding on the fire Shorts (11-30, short-08/09) was the tagline
"One everyday English word a day, taught in ten languages." cut off mid-word at the right
edge: on portrait cards the footer fallback draws at full kicker size - 1347px of text
against 1005px of card width. `839edf8` shrinks the footer font until it fits (`_fit`).
Test: the real tagline keeps the outer 3 columns empty on a portrait render.

### Also verified

- **optimize.yml is healthy again**: run 46530567512 (22:47 UTC 11-30) succeeded with the apt
  retry fix - 9m17s, full title-swap pass. The 04:41 failure today ran from the pre-fix
  commit (b8a3647). Owner to-do item 2 from yesterday is closed; no dispatch needed.
- Bank mode is on (three explainer legs in flight since 07:04); the chain fix from yesterday
  holds - runs appear at most hourly plus chained banking legs, no no-op storm.
- Ten Tongues per-language medians (mature Shorts, unchanged since 11-30): Russian 86,
  Japanese 48, Urdu 48, Hindi 30.5, French 20 - the language, not the word, is the biggest
  single factor; the demand-picked words (speak 100, learn 100) test the word factor once
  they actually render and ship.

### Shipped this run

- `aa5f60f` mixed-script card rendering (tofu fix) + 2 tests.
- `839edf8` portrait footer shrink-to-fit + 1 test.
- `389c188` bounded stat-card zoom + width cap + 1 test (freeze detection re-verified on
  real renders).
- Full suite: 584 passed, 12 pre-existing failures (missing node locally for
  Remotion/render-engine/retry tests; they pass on runners).

### Measuring

- First demand-picked word that actually ships (speak/learn after the resume, or the next
  words run picking from the top of the demand table): does a 100-demand word beat the ~20
  network median within 48 h? Judge 48 h after each goes public.
- Next bank legs render with the fixed card zoom: no more "cut off at the frame edge"
  blocking findings on CARD slots (two bank runs had them: tradewinds 11-30 and 12-01).
- Words QA failures by cause: tofu findings should drop to zero from today (three episodes
  in a row had them).
- Unchanged: Ten Tongues title A/B and hour rotation (judge 2026-12-04/08 - A-side note:
  "How to Say" mature n=10 median 12.5 vs B n=96 median 24, but the hour-rotation confound
  runs to 12-08), native-language tags (2026-12-02), round 5 visuals (2026-12-08),
  Related video (2026-12-09), quick vs standard Shorts (January; still 0 quick explainer
  Shorts public - every published Short is 29-73 s).

### Owner to-do (ArtifactData unavailable in this headless run; carry to the to-do artifact)

1. **Instagram refresh failing on all four accounts** (carried, priority 1). Tokens expire
   2026-12-28; without regeneration Reels publishing dies on every channel. Two accounts
   need an in-app security checkpoint completed first.
2. **Resume the two demand-picked words** (new, priority 2): approve or run
   `gh workflow run words.yml -f resume_id=tentongues-2026-12-01-learn` and the same with
   `-speak`. Both are paid, checkpointed, and only need a re-render with today's tofu fix.
   No model cost. (Words workflow dispatches need owner approval from my session.)
3. Decide on the three legacy failed YouTube rows (carried, priority 3): re-render with
   `--resume <id> --rebuild` or kill them.
4. Bank-mode window: the in-flight bank run (started 07:04) still has the old card-zoom
   code; if its tradewinds leg blocks on cut-off text again that bundle just needs a
   `--resume <id>` retry after it finishes - the fix is already on main.
5. Film recap inbox: owner still needs to add rights sidecars to inbox films (carried);
   films without them stay `needs rights`.

### Skipped in this headless run

- ArtifactData scoreboard update and todos read (steps 5-6): no ArtifactData here; the
  scoreboard table above is the record for the next session to sync.
- Browser steps (Search Console indexing, Studio analytics reading, Community posts,
  Related video links): no browser in this run. No new long video went public since the
  last run's posts (the Voyager long is public but predates this run's scoreboard pull and
  posting is capped at one per video; check `community_post_<id>` settings next session).

## Loop run: 2026-12-01 10:05 UTC (LunaRoute, headless)

### Scoreboard (`data/scoreboard/2026-12-01T10.json`, pulled 09:08 UTC)

| channel | long n / median / best | short n / median / best |
|---|---|---|
| futurework | 19 / 7 / 27 | 64 / 7.0 / 92 |
| tradewinds | 15 / 1 / 59 | 67 / 6 / 265 |
| escapevelocity | 15 / 7 / 31 | 63 / 24 / 620 |
| tentongues | 15 / 2 / 35 | 115 / 22 / 924 |
| filmreview | 2 / 46.5 / 87 | 7 / 40 / 428 |

Best long: Frame and Argument 87 (0.9% of 10,000). Best Short: "Rice in Russian: ris" 924
(2.3% of 40,000). vs the 08:00 run: one new Short (Star in Hindi, 0 views, 0.2 d); every
median and best unchanged - no video in the network gained 10+ views in the two hours
between pulls. The Moon-in-Japanese "How to Say" Short from yesterday's note held at 110
views (no new velocity). Nothing is within 43x of target.

The 07:08 pull was saved twice by the last run's template filename (the 08:00 run wrote
`2026-12-01T09.json` at 07:08 UTC); I preserved that baseline as `2026-12-01T07.json` before
pulling a fresh `T10` snapshot, so the diff above is honest 2-hour deltas.

### Incident found and fixed: five of the last eight syncs failed and skipped Ten Tongues fill-gap (800d963)

Every sync run since 11-30 00:15 has run its `python -m pipeline.sync` step green and then
died in the "Release enabled stockpiles" step (runs 252, 253, 257, 259, 260): a held or
orphaned `stockpile_lock_release_escapevelocity` (written 06:48:19 UTC today by a holder no
surviving log identifies; its cleanup DELETE appears in no workflow log I can still read)
makes the first channel release raise, `bash -e` aborts the loop, and the whole workflow
exits before the Ten Tongues `--fill-gap` step. The lock's 3 h TTL is the only self-heal, and
TTL takeover needs a sync to actually reach the release step.

- `800d963`: the per-channel loop now catches each channel's failure, emits a `::warning::`
  annotation, continues with the remaining channels, and still exits non-zero (the run stays
  red - a blocked release should stay visible); the fill-gap step runs under `if: always()`,
  so the words channel's never-miss-a-day safety net executes even when a release failed.
- Lock expiry verified: the orphaned EV lock passed its 3 h TTL at 09:48 UTC, so the 12:15
  sync should be fully green on all three explainer releases as well.
- Not changed: the lock semantics (fail-closed across runners, TTL takeover, owner-only
  manual lock removal), bank/stockpile workflows, gate settings.
- Tests: `test_sync_release_failure_never_skips_words_fill_gap` pins the workflow shape.

### Second incident: 95% of banked explainer bundles have no hub article (948f16f)

62 of the 65 explainer bundles banked since 11-27 (172 of the 182 pending overall) are
`article_failed` - every bank run on LunaRoute loses its article to the same two validation
failures: "Evidence needs distinct registered domains / distinct organizations" (the model
cites one source in 3-4 boxes despite 4 distinct supplied sources being available) and "CTA
needs channel YouTube link". Released bundles therefore go to YouTube with no hub SEO page,
no Facebook article share and no YouTube description article link - the entire hub funnel is
missing for banked content, which is now the main production path (bank mode on since 11-27).

- `948f16f`: both prompts now state what the validator enforces: exactly 3-4 evidence boxes
  each from a DIFFERENT source organization and registered domain (never the same domain
  twice; when a box's only available source is already cited, it belongs in plain prose
  unboxed), and a CTA with the exact channel URL as a Markdown link. The repair prompt
  carries the rule only when evidence/CTA fields are being repaired. Prompt-only change -
  no new model calls, no schema changes, blog-rules.md already required this.
- Tests: 2 new prompt assertions in `tests/test_article.py`.
- Note: the in-flight bank run 46613853008 (started 09:10, on pre-fix commit) may bank up to
  3 more article-less bundles; the chained successor runs on the fix.

### Words runs and failed publications

- Both demand-100 words (speak, learn) are still `qa_failed` from the tofu bug fixed in
  `aa5f60f`; the resume dispatches still need owner approval (carried to-do). Ten Tongues is
  not at risk meanwhile: today is covered (STAR released from the 11-29 bundle) and tomorrow
  is covered (WIND from 11-30), with 32 banked words bundles in inventory.
- 5 failed YouTube publication rows, all daily Shorts, all unrecoverable (no queue media, no
  artifacts): three from 11-30 (`StorageApiError: Bucket not found` - pre-homelab-store refs)
  and two from 12-01 (`homelab ssh failed: Connection timed out` - the tailnet was
  unreachable at upload time). They need `--resume <id> --rebuild` (daily Shorts re-render
  from the saved `daily_script` with no model cost) or deletion - owner decision, see to-do.

### Experiment status

- Native-language tags (judge tomorrow 2026-12-02): pre-cohort (11-16..11-24, n=78) median
  3.35 v/day vs post-cohort (11-25..11-29, n=24) median 3.10 - no visible lift, but the
  post cohort is small and confounded (word choice, the title A/B running over it). Judge
  tomorrow with the fuller cohort.
- Ten Tongues title A/B (judge 2026-12-04): A "How to Say" mature n=10 median 4.5 v/day vs
  B n=98 median 3.1 - A's lead persists but n is still small; no change before 12-04.
- Demand-picked words: no demand-picked episode has shipped yet (both QA-failed on the tofu
  bug; STAR today was a pre-scoring word). The experiment has not started.

### Measuring

- Next syncs (12:15 UTC onward): green "Release enabled stockpiles" on all three channels;
  `::warning::` annotations only when a lock is genuinely held; fill-gap always runs.
- Bank runs on `948f16f`: article_failed bundles per leg should fall from ~100% toward a
  minority. Judge from the next 6 banked explainer bundles (roughly 2026-12-02).
- The two 12-01 ssh-timeout failures: watch whether the tailnet blip repeats (if it does, the
  store's connect timeout or retry may need work; single occurrence is not evidence).

### Owner to-do (ArtifactData unavailable in this headless run; carry to the to-do artifact)

1. **Instagram refresh failing on all four accounts** (carried, priority 1). Tokens expire
   2026-12-28; two accounts need an in-app security checkpoint first.
2. **Resume the two demand-picked words** (carried, priority 2):
   `gh workflow run words.yml -f resume_id=tentongues-2026-12-01-learn` and the same with
   `-speak`. Paid, checkpointed, only need a re-render with the tofu fix.
3. **Decide on the 8 unrecoverable failed YouTube rows** (priority 3; 3 legacy + 5 new):
   re-render with `--resume <id> --rebuild` (no model cost - the daily Shorts keep their
   `daily_script`) or delete the rows. New rows: futurework-2026-11-30-short-am-i-going...,
   escapevelocity-2026-11-30-short-nasa-spacecraft...,
   tradewinds-2026-11-30-short-america-is-making...,
   tradewinds-2026-12-01-short-european-gas-prices...,
   escapevelocity-2026-12-01-short-the-jwst-may-have-found...
4. **Community post for the Voyager 1 long** (priority 2, new): LyoDev4J_g8 went public
   2026-11-30 16:00 and has no `community_post_` setting yet. Needs the owner's browser
   session (this headless run has no Chrome).
5. Film recap inbox rights sidecars (carried).

### Skipped in this headless run

- ArtifactData scoreboard update and todos read (steps 5-6): no ArtifactData here; the
  scoreboard table above is the record for the next session to sync.
- Browser steps (Search Console indexing, Studio analytics, Community posts, Related video
  links): no browser. The Voyager 1 Community post (to-do 4) and any Related-video links for
  the last 7 days of Shorts are left for the owner's Claude session.

## Loop run: 2026-12-01 14:20 UTC (LunaRoute, headless)

### Scoreboard (`data/scoreboard/2026-12-01T13.json`, pulled 13:12 UTC)

| channel | long n / median / best | short n / median / best |
|---|---|---|
| futurework | 19 / 7 / 27 | 65 / 7 / 92 |
| tradewinds | 16 / 1.0 / 59 | 67 / 6 / 265 |
| escapevelocity | 15 / 7 / 31 | 63 / 24 / 620 |
| tentongues | 15 / 2 / 35 | 119 / 21 / 924 |
| filmreview | 2 / 46.5 / 87 | 7 / 40 / 428 |

Best long: Frame and Argument 87 (0.9% of 10,000). Best Short: "Rice in Russian: ris" 924
(2.3% of 40,000). vs the 10:05 pull: six new videos (tradewinds Hormuz long, futurework
daily Short, four hello language Shorts - all 0.2 d old), and only two videos in the whole
network gained >=8 views in 3 h ("How to Say Moon in Japanese" +15 to 125 in its first day,
"Egg in Urdu" +11 to 85 at 7.9 d). Nothing is within 43x of target.

The demand experiment's first episode (hello, autocomplete 10/10) shipped **7 of 10
languages short**: 4 QA-failed on the narrow-card tagline bug (Mandarin 01, Spanish 03,
Portuguese 06, Italian 10 - fixed on main at 12:27 in 839edf8, after this episode rendered)
and 3 lost their YouTube upload to the tailnet outage below (Hindi 02, French 04, Japanese
09). The long + 6 languages are live. Judge hello on 2026-12-03 for the 6 that did ship.

### Incident found and fixed: third tailnet blip in three days; store transport had no real backoff (6786b89)

11:21-12:46 UTC the home-server store was unreachable from GitHub runners (reachable from
the local tailnet node the whole time, so the server never went down - a path/relay blip).
Damage: 10 bank runs red in a row (the chain re-dispatches every ~5 min; each died at the
`space()` preflight after paying setup), the 12:15 sync's stockpile release broke with a
`BrokenPipeError` mid-download at 12:45 - minutes *after* connectivity returned - and 5
publication rows became unrecoverable (3 hello language Shorts + tradewinds gas Short +
EV JWST Short; the store is the only place queue media exists, and the upload-time
checkpoint never got written).

Root cause in code: `HomelabStore._run` retried connection failures (ssh 255) only
15/30/45 s - 90 s total, no match for even a short blip - and a *hung* ssh
(`TimeoutExpired`) escaped uncaught and killed the caller with no retry at all.
`_copy` retried scp three times with **zero** wait between attempts, so any blip longer
than a few seconds burned every attempt instantly (the 12:15 release died this way inside
the outage's last minutes).

- `6786b89`: one shared `RETRY_WAITS = (15, 60, 180, 600)` ladder (5 attempts, ~14 min of
  waits) for both `_run` and `_copy`; hung ssh now retries like a refused one; command
  errors still fail at once (a permission error must not spin for 14 minutes); the
  exhausted ladder reports the last error. Partial scp copies stay invisible (`.part` +
  atomic `mv` unchanged). Worst-case added latency is well inside every caller's job
  timeout (45-350 min) and only occurs on failure.
- Verified: 5 new mocked-transport tests plus a live round-trip against the real store
  (put/get/checksum/delete on a fresh nested key) - the memory note about round-tripping
  the store after transport changes is what caught the 11-30 scp bug early.
- Not changed: bank/stockpile workflows, lock semantics, gates.
- Honest limits: an ~85-min outage still exhausts the ladder. What the ladder buys is the
  common case (seconds-to-minutes blips, and failures at the tail end of longer ones,
  like today's sync release). The general cure for long outages is the owner-approved
  auto-retry TODO (rebuild from saved scripts), not a longer sleep.

### Also found: orphaned EV release checkpoint (no data lost)

The BrokenPipe hit the brown-dwarfs bundle after all 9 of its videos were already live;
its stockpile checkpoint still says `released: False` and it is Drive-backed (banked before
the homelab switch), so the next sync retries it from Drive and finishes the cleanup. No
action needed; it self-heals. All three explainer channels did release their 3/day today.

### Test suite state (honesty note)

`PYTHON_DOTENV_DISABLED=1 pytest tests -q`: 595 passed, 12 failed. All 12 fail identically
on a clean checkout of main before my change (verified by stashing): 10 are
Remotion/render tests needing the git-ignored `motion/node_modules`, plus
recap-gate/retry/stale-runs/upload-idempotency ones that fail on environment/fixture
paths in this local tree. My area (media store, prune, lost media, drain, recovery:
63 tests) passes fully, and the 5 new transport tests pass.

### Experiment status

- Quick vs standard Shorts: still 0 public explainer Shorts under 30 s - every published
  Short is 29-73 s. Not startable from here; the shorts_daily word target (80-115) does
  not reach sub-30 s. Judge in January or drop.
- Ten Tongues title A/B (judge 2026-12-04): A "How to Say" mature n=10 median 4.45 v/day
  vs B n=98 median 3.0 - A's lead persists; no change before 12-04.
- Native-language tags (judge 2026-12-02): unchanged from the 10:05 numbers.
- Demand-picked words: the hello long + 6 languages are the first cohort; 4 languages were
  QA-blocked by the tagline bug and 3 lost their upload to the outage. Judgment on
  2026-12-03 for what shipped.

### Measuring

- Next tailnet blip: does a bank/sync run survive it green (ladder holds)? Watch the next
  24 h of bank/sync runs; the current 13:33 bank run (3 legs producing) should finish clean.
- hello resume (owner dispatch): the 7 missing languages should re-render (tagline fix
  verified locally: rightmost footer pixel x=893 of 1080, inside the 1005 margin) and
  publish. Judge the full 10-language cohort from 2026-12-03.
- Bank runs on 948f16f (article prompts): judge article_failed rate from the next 6
  banked explainer bundles (~2026-12-02); today's banked bundles were checked before
  the run closed.

### Owner to-do (ArtifactData unavailable in this headless run; carry to the to-do artifact)

1. **Instagram refresh failing on all four accounts** (carried, priority 1). Tokens
   expire 2026-12-28; two accounts need an in-app security checkpoint first.
2. **Resume the hello episode to recover 7 languages** (new, priority 2):
   `gh workflow run words.yml -f resume_id=tentongues-2026-12-01-hello`. One dispatch
   re-renders all 10 language Shorts from the saved episode (no model cost) and publishes
   the 7 missing ones; the tagline fix (839edf8) is verified locally to fit the frame.
   Also still pending: the two demand-100 words (learn, speak) QA-failed on the tofu bug
   - same `--resume` path with their ids.
3. Decide on the 8 unrecoverable failed YouTube rows (carried, priority 3; 3 legacy +
   5 from today's outage): `--resume <id> --rebuild` (daily Shorts re-render free from
   saved scripts) or delete. Note: after today's fix, new blips should stop creating
   these rows.
4. Community post for the Voyager 1 long (carried, priority 2): LyoDev4J_g8 public since
   11-30, no `community_post_` setting yet; needs the owner's browser session.
5. Film recap inbox rights sidecars (carried).

### Skipped in this headless run

- ArtifactData scoreboard update and todos read (steps 5-6): no ArtifactData here; the
  table above is the record for the next session to sync.
- Browser steps (step 9: Search Console indexing, Studio analytics, Community posts,
  Related video links): no browser. The Hormuz long went public today but the Community
  post needs the owner's signed-in session (to-do 4 covers Voyager; next session should
  check `community_post_` for the Hormuz id too).

## Loop run: 2026-12-02 12:00 UTC (LunaRoute, headless)

### Scoreboard (`data/scoreboard/2026-12-02T11.json`, pulled 11:10 UTC)

| channel | long n / median / best | short n / median / best |
|---|---|---|
| futurework | 21 / 4 / 27 | 71 / 7 / 115 |
| tradewinds | 16 / 1 / 59 | 69 / 5 / 265 |
| escapevelocity | 16 / 6 / 31 | 70 / 19.5 / 620 |
| tentongues | 16 / 3 / 35 | 131 / 20 / 924 |
| filmreview | 2 / 47 / 88 | 7 / 40 / 428 |

Best long: Frame and Argument 88 (0.9% of 10,000). Best Short: "Rice in Russian: ris" 924
(2.3% of 40,000). The growth story of the day is "How to Say Moon in Japanese (tsuki)":
+601 views overnight to 726 at 1.9 days (386/day) - the network's fastest Short ever, ~4x the
previous best's velocity. It is A-variant (search-phrase title) + demand-picked word (hello
was first, moon scored high) + Japanese. Today's Wind shorts repeat the shape at 0.2 days:
Japanese 127, Urdu 93, Mandarin 84 - everything else single digits, so the effect is
language+word specific, not a channel lift. Honest caveat: one video is one data point; the
Japanese pairing is 2-for-2 (Moon 726, Always 232 at 3 days) but Wind is hours old.

vs yesterday 15:55: tentongues short n 119->131 (12 new: hello long's remaining languages
and the WIND cohort), futurework short n 64->71, escapevelocity 63->70, two explainer longs
public (Hormuz 12-01, Dimorphos + infostealer dump 12-02). Longs still hold 8-23% viewed;
Shorts 30-45%. Nothing else in the network gained >= 16 views in 20 h.

### The owner paused the pipeline this morning - state and safety (0136717)

Found mid-run: `pipeline_paused` = true since ~06:08 UTC (produce run 06:08 logged "paused";
the 09:30 shorts run skipped all three channels). `scripts/pause_schedule.py` (owner
decision 2026-12-02, uncommitted local script by the developer session) has pulled 176
videos off their scheduled slots so far (publish_at -> 2099, kept private, originals saved
in setting `paused_publish_at` + out/pause/publish_at.json); 259 are still scheduled
(earliest 2026-12-24) and the script is quota-capped at 51 units per video, so the owner is
still mid-pause. Bank mode was turned off the same morning (bank_mode_enabled false,
bank_until 2026-12-31 left over). Everything already public stays public; the WIND episode
(produced 03:30 before the pause) is fully live; the NEW episode produced by the same run
was uploaded, then parked.

What I verified, then shipped:

- The pause holds on its own: produce/shorts/words/bank all gate on `pipeline_paused`
  (run rows confirm the 06:08 and 09:32 skips), no queued YouTube rows exist, the 10:03 sync
  touched zero publications, and sync's stockpile release exits read-only when the rate is 0.
  Nothing new will publish while paused.
- One real footgun found: sync's schedule compression (`compress()`) counts publish_at 2099
  rows as movable future slots - if `compress_schedule_enabled` ever flips back on (it is
  off today, owner turned it off), the next sync would silently re-slot every parked video
  and effectively un-pause the network. `0136717` fixes `reschedule.movable()` to skip
  2099 rows by default; only an explicit `include_parked=True` (used by the resume script)
  sees them. Test pins both behaviours.
- Shipped the missing counterpart: `scripts/resume_schedule.py` restores parked videos
  earliest-first when the owner is ready (original slots from the backup, 51 units each,
  capped per run, dry-run default). `--compress` instead re-slots the channel's whole future
  queue together so parked and never-parked rows cannot collide. Original slots that went
  stale while parked (<= now + 1 h, e.g. today's 13:00/15:00/18:00 slots) get the next free
  calendar slot - a restored past publishAt would publish immediately; children follow their
  parent's restored slot and never double-book a live row (verified in a seeded simulation).
  7 new tests; dry runs against the live DB print state and write nothing.

This is the correct growth-loop move for today: the single biggest risk to the network's
data integrity is the pause mechanism itself being half-built (no resume path, compression
able to silently undo it). Growth levers are moot until the owner resumes.

### Experiment status

- Ten Tongues title A/B (mature, >= 2 days): A "How to Say" n=14 median 14.5 views / 3.63
  vpd; B "Word in Language" n=98 median 24.5 / 2.83 vpd. A's median vpd still leads, but the
  per-language matched view is honest and muddy: Russian A 38.6 vs B 8.6; Hindi A 8.8 vs B
  2.8; but Japanese B 8.1 vs A 5.6 (one A sample), Mandarin/Urdu/Italian B ahead. The signal
  is "A wins on Russian and Hindi, language dominates everything" - keep the alternation,
  judge 2026-12-04 as planned; do not call it on 14 samples.
- Duration: Ten Tongues quick <30s n=31 median 27 vs 30-35s n=77 median 20 - the quick side
  still leads (was 30 vs 19.5 on 11-30). Explainer quick Shorts: only 4 public (2 DART child
  shorts 20-27s today, one FW 27s, one TW 29s) - sprint 3's tightened scripts are producing
  some naturally; need 10+ to judge, keep counting.
- Demand-picked words: moon/hello/wind are the three demand-era episodes; moon Japanese is
  the breakout, wind Japanese/Urdu/Mandarin lead today's cohort. The two demand-100 words
  (speak, learn) are still qa_failed from the tofu bug - with the pipeline paused, resuming
  them is owner territory (they would publish).
- Per-language medians (mature Shorts): Russian 118 median views (14.6 vpd), Japanese 71.5
  (6.8), Urdu 49 (4.9) vs Portuguese 12 (1.3), Mandarin 13 (1.3). Russian holds its ~5x
  network-median position across words; the hour-rotation experiment still runs (judged
  2026-12-08).

### Owner to-do (ArtifactData unavailable in this headless run; carry to the to-do artifact)

1. **Decide the pause endgame** (new, priority 1): 176 videos are parked (publish_at 2099),
   259 still hold real future slots, and pause_schedule.py is quota-capped. Keep re-running
   it daily until 0 remain if the goal is a full stop; when ready to resume:
   `PYTHONPATH=. .venv/bin/python scripts/resume_schedule.py` (dry run first, then --apply,
   repeat daily until 0 left; --compress to re-slot tight instead of restoring original
   slots). Then set `pipeline_paused` false and `compress_schedule_enabled` as desired.
2. **Instagram token refresh still failing** (carried, priority 1; expires 2026-12-28;
   @tradewindsreport still behind its security checkpoint).
3. **Community posts pending** (carried+new, priority 2, browser): Voyager 1
   (LyoDev4J_g8), Hormuz (zGOfJSXBdFw), infostealer dump (68GdiIyE5NY), Dimorphos
   (pu3H0A3_-_Q) - no `community_post_` setting on any of the four.
4. **Related video links** (carried, priority 3, browser): 123 public child Shorts from the
   last 7 days have no `yt_related_set_` setting; cap 15 per run in the owner's session.
5. **The 8 unrecoverable failed YouTube rows + hello's 7 missing language Shorts +
   speak/learn QA failures** (carried, priority 3): with the pipeline paused these resume
   paths would publish immediately on success - fold them into the resume decision in (1).

### Skipped in this headless run

- ArtifactData scoreboard + todos (steps 5-6) and all browser steps (Search Console
  indexing, Studio Reach analytics, Community posts, Related video links): no browser and
  no ArtifactData here; the tables above are the record for the next session to sync.
- No growth-lever code changes: sprint 3 (uncommitted on this tree by the developer
  session) is the lever now, and it ships through that session's own testing; the pause
  made publishing-side levers moot for today.

### Measuring

- Pause integrity: until the owner finishes pausing, each run should re-check that (a) no
  publication row gains a real future slot, (b) no queued rows appear, (c) sync stays green
  without touching publications. Resume correctness (stale-slot guard, no collisions) is
  pinned by tests; the first real `--apply` is the owner's.
- Moon-in-Japanese at 726: does it keep compounding (search-suggested traffic compounds) or
  flatline after day 3? Next run's pull answers it; if it passes "Rice in Russian" 924's
  total inside 4 days, the search-phrase + demand-word + Japanese combination becomes the
  template to replicate the moment the pipeline resumes.
- Explainer quick Shorts: count public <30s Shorts each run; judge at 10+.

## Loop run: 2026-12-02 15:30 UTC (LunaRoute, headless)

### Scoreboard (`data/scoreboard/2026-12-02T15.json`, pulled 15:08 UTC)

| channel | long n / median / best | short n / median / best |
|---|---|---|
| futurework | 21 / 4 / 27 | 71 / 7 / 115 |
| tradewinds | 16 / 1 / 59 | 69 / 5 / 265 |
| escapevelocity | 16 / 6 / 31 | 70 / 19.5 / 620 |
| tentongues | 16 / 3 / 35 | 131 / 20 / 924 |
| filmreview | 2 / 47 / 88 | 7 / 40 / 428 |

Best long: Frame and Argument 88 (0.9% of 10,000). Best Short: "Rice in Russian: ris"
924 (2.3% of 40,000). Nothing is within 30x of target; medians are unchanged since
the 11:10 pull (the pause means nothing new went public - 0 new videos network-wide).

- **Moon-in-Japanese answered the compounding question: yes.** 726 -> 865 in 4 h (+139,
  still accelerating relative to age: 423/day at 2.0 days, up from 386 at 1.9). For
  comparison, Rice-in-Russian took 11.1 days to reach 924 (83/day lifetime). Moon is on
  pace to pass it inside 4 days from upload. The search-phrase title + demand-picked word +
  Japanese/Russian language combination is now 3-for-3 (Moon JA, Wind RU 145@0.4d,
  Moon RU 125@2.1d). When the pipeline resumes, this is the template; the next
  demand-100 words are good/easy/music (autocomplete confirms "good in japanese",
  "easy in japanese", "music in japanese" all exist as typed phrases).
- **WIND cohort at 0.4 d: Russian 145, Japanese 131, Urdu 111, Mandarin 92 - then a cliff
  to Portuguese 12, French 3, German 0.** Same shape as Moon. The per-language medians
  (mature Shorts, >= 2 d): Russian 118, Japanese 95, Urdu 41.5, Hindi 33.5 vs Mandarin 13,
  Portuguese 12, German 10. Russian and Japanese hold ~5-9x the bottom languages across
  every word, so the effect is the language itself, not the word. The A/B title verdict
  stays open to 2026-12-04 as planned; per-language matched pairs still muddy it
  (Japanese A 449.5 median vs B 95 on n=2 vs 11 - A's two samples are Moon and
  Moon-adjacent; do not call it yet).
- **futurework's two infostealer-dump child Shorts are the channel's best day-one ever**:
  115 and 111 views at 0.4 d (previous best: 92 in 34.5 days). Both are search-shaped
  titles ("Snowflake wasn't hacked. Logins were." / "2 billion logins sat in an open
  database"), both 27-31 s. One data point each, but it repeats the Ten Tongues finding
  on a second channel: search-phrase titles pull the first-day push. The 47s siblings on
  the same parent sit at 44-45.
- Quick vs standard Shorts: still unjudgeable - 4 explainer quick (<30 s) Shorts public,
  only 1 mature (3 views, tradewinds). Standard 30-40 s mature median is 5 (n=8). Keep
  counting; January judgment unchanged.

### Shipped: legacy uncertain-upload rows can now adopt their live video (c8352e1)

Found by inspecting the one row stuck `uploading` network-wide: publication 383
(escapevelocity "This Mars Rock May Be Older Than Its Crater") has sat uncertain since
2026-11-04 while its exact-title video (--rRW7VRXNo, 48 views) is verifiably public.
Root cause: claims written before 9b4a62b (2026-11-09) carry no `attempted_at`, the
publications table has no `created_at` column, so `attempted` is always None - and
reconcile's candidate window requires a truthy `attempted`, while the same-title match
blocks the no-upload branch. Such a row can never resolve: it forces a full
uploads-playlist scan (real quota units) from every sync cycle, and the uncertainty guard
blocks every retry of the content forever.

Fix: when `attempted` is None, a UNIQUE same-title match adopts the remote id;
2+ matches adopt nothing, and the 24 h no-match queueing path is unchanged. Verified
against the live DB row with a mocked playlist (decision: adopt --rRW7VRXNo); the real
dry run correctly failed closed on today's quota (9000/10000 spent), so the adoption
fires on the next quota day's sync automatically. No re-upload can result: adoption
writes the platform id, and the pre-existing idempotency guard treats a known remote id
as authoritative. 2 new tests (unique adopts; ambiguous never does); 36 reconcile +
idempotency tests pass.

### Pause integrity check (all green)

- `pipeline_paused` still true; no queued YouTube rows; 1 `uploading` row is the legacy
  one above (not pause-related). Nothing new published since the 11:10 pull.
- All 176 parked rows are live-but-private with publishAt removed - the pause script's
  YouTube-side publishAt strip works.
- **Found: 259 rows still hold REAL future publishAt slots, earliest 2026-12-24T22:00
  (escapevelocity) and 2026-12-25T06:00 (futurework).** Verified on YouTube's side: the
  earliest row still has `publishAt: 2026-12-24T22:00:00Z`. If the owner's intent is a
  full stop, `scripts/pause_schedule.py --apply` must keep running daily (quota-capped
  at 51 units/video) until 0 remain; at today's pace that is ~5 more daily runs. If the
  intent was only a short pause, no action needed before Dec 24.
- Bank runs at 02:53/04:04 failed on transient LunaRoute QA-vision `server_error` (no
  provider fallback, by design); the 04:54 run succeeded and banked bundles. The owner
  then cancelled banking at 05:46 (bank_mode_enabled false) - consistent with the pause.
- Quota ledger: 9000/10000 units today with 0 uploads - normal for this pipeline
  (5 of the last 10 days hit the 9000 ceiling; sync's reads and thumbnail retries are
  the burners).

### Owner to-do (ArtifactData unavailable in this headless run; carry to the to-do artifact)

1. **Pause endgame deadline: 2026-12-24** (updated, priority 1): 259 rows still hold
   real future slots; the earliest goes public automatically on 2026-12-24T22:00 UTC.
   Either keep running `PYTHONPATH=. .venv/bin/python scripts/pause_schedule.py --apply`
   daily until it prints 0 left (backup of original slots is already saved: 435 slots),
   or decide the pause ends before then and use `scripts/resume_schedule.py` (dry run
   first; `--compress` re-slots tight). Then set `pipeline_paused` false.
2. **Instagram token refresh still failing** (carried, priority 1; expires 2026-12-28;
   @tradewindsreport still behind its security checkpoint).
3. **Community posts pending** (carried, priority 2, browser): Voyager 1 (LyoDev4J_g8),
   Hormuz (zGOfJSXBdFw), infostealer dump (68GdiIyE5NY), Dimorphos (pu3H0A3_-_Q).
4. **Related video links** (carried, priority 3, browser): public child Shorts from the
   last 7 days without `yt_related_set_` settings.
5. **8 unrecoverable failed rows + speak/learn QA failures** (carried, priority 3):
   fold into the resume decision.

### Skipped in this headless run

- ArtifactData scoreboard + todos (steps 5-6) and all browser steps (step 9: Search
  Console, Studio Reach, Community posts, Related video): no browser/ArtifactData here.
  The tables above are the record for the next session to sync.
- No new growth-lever A/Bs: with the pipeline paused, nothing can publish, so starting
  a new experiment now would only add parked rows. The search-phrase + demand-word +
  JA/RU template is documented above for the resume day.

### Measuring

- Row 383 adoption: the next sync cycle with quota headroom should flip it to live with
  platform_id --rRW7VRXNo and content status published. If it does not, the next run
  investigates the unique-match guard.
- Moon-in-Japanese total vs Rice-in-Russian 924: if it passes within 4 days of upload
  (by 2026-12-05), the template is confirmed a second time and the resume-day plan
  becomes "release demand-100 words in Japanese and Russian first".
- Pause integrity until Dec 24: parked count 176 stays or grows only via the owner's
  script; no publication row gains a real future slot except the 259 already scheduled.

## Loop run: 2026-12-03 02:00 UTC (LunaRoute, headless)

### Scoreboard (`data/scoreboard/2026-12-02T21.json`, pulled 21:08 UTC — no new pull today; quota day is still 2026-12-02 LA time, and nothing has published since)

| channel | long n / median / best | short n / median / best |
|---|---|---|
| futurework | 21 / 4 / 27 | 71 / 7 / 110 |
| tradewinds | 16 / 1 / 59 | 69 / 5 / 265 |
| escapevelocity | 16 / 7 / 33 | 70 / 19.5 / 620 |
| tentongues | 16 / 3 / 35 | 131 / 21 / 924 |
| filmreview | 2 / 47 / 88 | 7 / 40 / 428 |

Best long: Frame and Argument 88 (0.9% of 10,000). Best Short: "How to Say Moon in
Japanese (tsuki)" 902 (2.3% of 40,000). 419 public videos, 0 new since the 15:08 pull —
the pause holds. Videos are still moving though: +37 on Moon-Japanese in 6 h (865 -> 902
at 2.3 d, 392/day lifetime pace; it passes Rice-in-Russian's 924 in ~hours, not days).

### What changed since the last run

- Nothing published (pause; expected). Row 383 (legacy uncertain escapevelocity Short) is
  STILL `uploading`: yesterday's adoption fix (c8352e1) landed 20:40 UTC, after the last sync
  of the day, and today's LA quota day has 9000/10000 units spent, so reconcile's read
  reserve is gone until the quota day rolls at 08:00 UTC. The next sync with headroom (any
  sync after 08:00 UTC on Dec 3) should flip it to live with platform_id --rRW7VRXNo —
  next run verifies this.
- Pipeline integrity, all green: 176 parked rows (publish_at 2099), 259 live rows still hold
  REAL future slots (earliest 2026-12-24T22:00 escapevelocity, then 2026-12-25T06:00
  futurework), 0 queued YouTube rows, quota 9000/10000 with 0 uploads (sync reads/thumbnail
  retries are the burners; 5 of the last 10 days hit the 9000 ceiling). Banked inventory:
  1293 rows (tentongues 347, tradewinds 325, futurework 321, escapevelocity 300); banked
  longs by production date: Dec 1: 29, Dec 2: 10 — banking was healthy until the owner
  switched it off at 05:46 Dec 2, consistent with the pause.
- speak/learn (demand-100 words) still qa_failed from the pre-fix tofu bug. Confirmed the
  fix is proven: the Dec 2 "new" episode renders the same class of mixed-script cultural
  notes ("red banners say 新年快乐") and passed QA 11/11 (long + 10 Shorts). Both episodes
  keep full paid checkpoints in qa_notes.words_episode. They are resume-ready the moment the
  pause lifts; a resume publishes, so it stays owner territory.

### Shipped: banked Ten Tongues episodes now release by search demand, not bank time (95fd30e)

The one durable change this run. `release_banked.pending()` released oldest-banked-first;
the tentongues bank (32 longs) was produced 2026-11-25/27 — before demand scoring existed
(2026-11-30) — so the resume-day queue opened with demand-23 stomach / demand-25 lamp
while demand-94 day waited ~10 slots deep. Every one of this channel's breakout videos is a
demand-picked word (moon, hello, wind) in a search-shaped title, so the release order is
the lever. pending() now sorts words channels by words.json demand (banked_at, then id, as
tiebreaks); unscored inventories and unknown words keep the exact old order, explainer
channels untouched.

Verified against the live bank: the queue now leads day (94), father (87), night (86),
today (86), mother (84); before: father, mother, brother, orange, room, potato. Explainer
pending lists (futurework 70, tradewinds 73, escapevelocity 63) still banked_at order.
7 words-bank tests pass incl. 3 new assertions (scored order, unscored inert, missing-word
zero, explainer branch not taken); full suite 841 passed, 10 failed — all 10 are the
pre-existing no-`node`-on-this-machine remotion/retry/recap failures, identical on clean
HEAD (verified by stashing).

Effect lands the day the owner resumes: sync's `banked_release_per_day` (currently 2) and
the words fill-gap will send the highest-demand banked words out first. If the demand thesis
is right, the banked cohort's first-week medians should beat the Nov-25/27 production
cohort's (Shorts median ~20).

### A/B state (judge dates unchanged)

- Title A/B (ten languages, day-parity): still muddy at n(B)=16 mature. Pooled
  views/day-normalised read: A median 5.2/mean 21.8 (n=98) vs B 5.7/36.3 (n=16) — B's mean
  is one Japanese outlier (Moon 423 vpd) away from A's. Per-language medians: Russian A 23.4
  vs B 45.5, Japanese A 35.0 vs B 216.1 — but n(B)=2 each. The honest read is unchanged:
  language dominates wording by ~5-9x, so keep the alternation; judge 2026-12-04 as planned.
- Quick vs standard Shorts: still unjudgeable — 1 mature explainer quick Short (3 views,
  tradewinds) vs standard 30-40s median 5-11 per channel. The infostealer cohort is the one
  to watch: both futurework search-titled 27-31s children hit 103-110 views at 0.6 d (the
  channel's best day-one ever), while their 47s siblings on the same parent sit at 44-47.
  When 10+ are mature, quick+search-shaped looks like the winning combination.
- Moon-in-Japanese vs Rice-in-Russian 924: Moon is at 902 at 2.3 d vs Rice's 11.1-day 924.
  It will pass within hours. Template (search phrase + demand word + JA/RU) confirmed a
  second time; the resume-day plan stays "release demand-100 words first, JA/RU Shorts lead".

### Owner to-do (ArtifactData unavailable headless; carry to the to-do artifact)

1. **Pause endgame deadline 2026-12-24** (carried, priority 1): 259 rows still hold real
   future slots; earliest goes public automatically 2026-12-24T22:00 UTC. Either keep
   running `PYTHONPATH=. .venv/bin/python scripts/pause_schedule.py --apply` daily until it
   prints 0 left, or run `scripts/resume_schedule.py` (dry-run first) to end the pause
   before then; then set `pipeline_paused` false. Note: today's scoreboard pull is the last
   before the quota day rolls; row-383 adoption needs a post-08:00-UTC sync.
2. **speak/learn resume commands** (carried, priority 2, needs the pause OFF first; both
   episodes are paid and checkpointed): `gh workflow run words.yml -f resume_id=tentongues-
   2026-12-01-speak` and `-f resume_id=tentongues-2026-12-01-learn` — the tofu fix is
   verified working on the Dec 2 "new" episode; these re-render and publish. Or bank them:
   they'd join the demand-ordered queue (speak/learn are demand-100, tied first).
3. **Instagram token refresh failing** (carried, priority 1; expires 2026-12-28;
   @tradewindsreport still behind its security checkpoint).
4. **Community posts** (carried, priority 2, browser): 13 posted, 40 public explainer longs
   still without one; the four named on 12-02 (Voyager LyoDev4J_g8, Hormuz zGOfJSXBdFw,
   infostealer 68GdiIyE5NY, Dimorphos pu3H0A3_-_Q) are all still pending.
5. **Related video links** (carried, priority 3, browser): 279 public child Shorts with a
   public parent still lack `yt_related_set_` (45 done) — the 15-per-run cap means this
   needs several sessions; not urgent while paused.
6. **8 unrecoverable failed rows + 2 qa_failed demand-100 words** (carried, priority 3):
   fold into the resume decision (item 1).

### Skipped in this headless run

- ArtifactData scoreboard + todos (steps 5-6) and all browser steps (step 9: Search
  Console, Studio Reach, Community posts, Related video): no browser/ArtifactData here.
- No new A/B experiments: with the pipeline paused, starting one only adds parked rows.
  The demand-ordered release queue is the resume-day experiment (item below).

### Measuring

- Demand-ordered bank release (the shipped change): when the owner resumes and the first
  banked words episodes go out, compare their first-week Shorts medians per language
  against the Nov-25/27 production cohort (~20 median). Judged: 2026-12-10 or the first
  week post-resume, whichever is later.
- Row 383 adoption: the next sync after 08:00 UTC Dec 3 should flip it live with
  platform_id --rRW7VRXNo. If the next run still shows `uploading`, investigate the
  unique-match guard (yesterday's c8352e1).
- Title A/B: judge 2026-12-04 (per-language medians by variant, n >= 4 per cell).
- Moon-in-Japanese: watch it pass 924 within hours; if its day-3 views/day stays >4x the
  channel's per-language median, the JA/RU-first release plan holds.
- Pause integrity: parked 176 / real-future 259 must not drift; earliest slot Dec 24 22:00.

## Growth sprint 1 (2026-12-06 ~20:00 UTC): new-style Shorts, target 10k views in 10 h

Measured with `scripts/shorts_scoreboard.py` (new, read-only), 30 lab Shorts since 2026-12-04.

| channel | Shorts | median views now (YT+IG) | median IG avg watch | length |
|---|---|---|---|---|
| tentongues | 14 | 1,273 | 10.9 s of 25 s (44%) | 25 s |
| worldinnumbers | 3 | 422 | 11.4 s | 35-39 s |
| howitworksdrawn | 2 | 302 | 5.7 s | 38-39 s |
| whereitallbegan | 3 | 212 | 8.2 s | 36-43 s |
| hiddenpowers | 3 | 181 | 6.8 s | 33-38 s |
| escapevelocity | 4 | 130 | 8.0 s | 36-44 s |
| islamheritage | 1 | 55 | 1.3 s | 39 s |

Best so far: Fish 3.1K, Cloud 2.3K in 9 h, Hand 2.8K, Apple 1.7K (IG only). Facebook 0 everywhere.
- Views stop growing after ~10 h: platforms test each Short with a small batch (~100-150 on IG) and
  only push further when watch time is high. Every Ten Tongues Reel with IG avg watch >= 11.4 s
  (~45%) broke out to 1.4-1.8K; every one at <= 10.4 s stalled at 180-420.
- Explain Shorts lose most viewers in ~5-8 s at 33-44 s long (15-25% watched): they never pass the test batch.
- Budget starvation: explain Shorts cost ~$0.35 per posted Short (repairs + failures), Ten Tongues ~$0.05.
  The 07:30 explain round used $2.74 of the $2.90 daily share, so later Ten Tongues slots skipped.
- Ten Tongues also lost 4 of 5 slots on 2026-12-06 to one word ("eye"): ASR hears "ojo" as "No jod",
  "œil" as "Oui", the word is never retired, so it is picked again (reported to the engine session).
- 10k views in 10 h on every video within 3 days is not reachable honestly: best ever is 2.3K in 10 h.
  Realistic 3-day goal: every Ten Tongues Short past 1.5K and one past 5K; explain channels past 500.

Changes (sprint 1):
1. `scripts/lab_budget.py check --channel`: explain channels 1 Short/day each, Ten Tongues up to 8/day,
   $0.60 of the daily share reserved for Ten Tongues (settings `lab_channel_daily_max`, `lab_tt_reserve_usd`).
   Hypothesis: +5-6 Ten Tongues Shorts/day at the same budget -> 3-4x total daily views.
2. Five more Ten Tongues-only slots (01:30, 05:30, 09:30, 13:30, 19:30 UTC) in daily-shorts.yml + homelab scheduler.
3. Asked the engine session: retire words that fail the speech check; explain Shorts to 20-25 s (55-70 words).
Judge: 2026-12-07 20:00 UTC (Ten Tongues Shorts/day, median views at 10 h, IG avg watch).

### Sprint 1 check (2026-12-06 19:47 UTC)
- Ten Tongues posted only 2 Shorts today (cloud 2,490 combined views, elephant 126 IG at 1.8 h). The cap of 8 did not bind: 12 runs today
  (8 of them manual engine-test dispatches) spent 3.89 USD against the 2.90 share, so the 19:31 TT slot hit "today's share used".
  Explain channels spent 3.38 of the 3.89 USD, and posted 3.
- The "eye" ASR loop cost the first 3 TT slots (02:43, 03:38, 04:49); the failed-word list (90ec005) is now live to stop that.
- The homelab was offline from about 17:00 UTC and 2 YouTube uploads failed. The parent fixed this (the home-server copy is best-effort) and re-uploaded them.
- No settings change: the budget rule held. Lesson: manual test dispatches come out of the same daily share; on test days, run them after the
  TT slots or accept fewer TT Shorts. The R&D check of the new engine (20-25 s, end card) runs at 22:17 UTC.

### R&D check: new lab engine (run 47674894631 onward), 2026-12-07 06:10 UTC
New engine = explain Shorts 20-25 s (64-72 words, was 92-114), end card Follow/Subscribe/Comment with handles,
TT voice mix + failed-word memory. Live API reads (YT videos.list, IG insights); the 1 h readings were lost with the scratchpad.
- Ten Tongues: 8 Shorts posted 02:00-04:00 UTC today (budget fix works). At 2-4 h: rabbit 2,240 combined (476 YT + 1,764 IG,
  best early pace yet), lion 776, butterfly 601, egg 528, snake 388, chair 290, shoe 244. IG avg watch 9.8-12.2 s (old 7.5-14.4).
- Explain, new (n=7): IG avg watch median 5.3 s (3.7-7.7) vs old median 7.7 s (4.9-17.2). As a share of length both are about
  20-25%, so the shorter cut kept the same share and lost seconds. Early YouTube is faster: at ~2.7 h ice cream 197, "disaster"
  313, Dome of the Rock 77 (Islam Heritage's old best was 53 after 61 h); old explain medians were about 60 YT after 24 h+.
- End card: no visible effect yet. Comments 0 on all new Shorts, shares 0-1, follows +0-1 per channel per day (IG 7 on every
  new channel). Needs a week of follower deltas, not one day.
- Change this sprint: none. Changing length or ending again now would mix two effects. Next: judge new vs old at 24 h
  (YT views, IG watch %); the research playbook's loop-ending and TT "surprising language first" tests wait for that.

## Growth round 2026-12-17: the 1,000-view wall, measured (owner: "very far from 1M views per video")

Data: 157 public YouTube lab Shorts, 2026-12-04 to 2026-12-17 (Supabase `publications` + 15,922 `metrics` snapshots),
plus YouTube Analytics per channel (traffic source, country, age, per-video engagedViews/likes/shares/subs; Analytics
quota only, no Data API units). Reproduce with `scripts/shorts_gate_report.py` (new, read-only).

### Diagnosis

1. **Two outcomes, not a spread.** A Short either gets YouTube's first test batch and lands at 900-2,000 views, or it
   stays at 2-350. 53 of 157 (34%) passed 800; **0 of 157 passed 2,000** (best: crocodile guess3 1,989; then Italian
   duo 1,566, crown 1,455, Jupiter 1,421). Winners reach 90% of their final views in a median 16 h, then go flat.
   For comparison, vidIQ's July 2026 study of 367k new channels: 20.9% of their Shorts reached 10,000 views in 30
   days (median Short ~1,300). Our median winner matches their median Short; our 10k rate is 0 of 157. Something
   specific stops the second wave.
2. **The gate is the swipe, not the ending.** "Stayed" = engagedViews / views (feed plays not swiped away at once):
   stayed >= 0.40 passed the gate 36 of 49 times; under 0.40, 8 of 60. Average view % adds little above 65% (Shorts at
   75%+ passed 8 of 20, often loops that were never shown). Winners' stayed is 0.44-0.57; losers' 0.29. On the Shorts
   feed overall, Ten Tongues keeps 14,327 of 35,415 plays (40%): six in ten plays are swiped off in the first second.
3. **Winners get no shares.** Per 1,000 views, winners get 7.4 likes, 0.13 shares, 0.68 subscribers and about 1 comment
   (usually our own question comment). Losers have about the same like rate (9.6). After the first batch, nothing
   tells YouTube to widen. Shares (sends) are the missing signal.
4. **Per channel, first-gate pass rate (Shorts >= 24 h old) / median views / median stayed:**
   Ten Tongues 41/67 (61%) / 935 / 0.42; How It Works Drawn 3/11 / 339 / 0.35; World in Numbers 2/11 / 273 / 0.29;
   Islam Heritage 2/11 / 160 / 0.24; Hidden Powers 2/11 / 116 / 0.21; Where It All Began 2/12 / 170 / 0.35;
   Escape Velocity 1/17 / 74 / 0.39; AI Shift 0/1-3 / 70. Ten Tongues has 50k of the 76k lab views.
5. **For explain channels, the scene matters, not the title.** The hand-built golive Shorts of 12-13/14 (acted 3D
   scene, question title) passed 10 of 12. Automatic engine Shorts passed 1 of 42 before 12-13 and **1 of 20 since
   12-15**, even with question titles (median 117; webb 12, Apollo 10 19, algorithm 44). The automatic explain engine
   cannot yet make the first second that passes the gate. It costs about $0.35 per posted Short, against ~$0.05 for
   Ten Tongues.
6. **Ten Tongues: crowding hurts a little; more posts do not add winners.** A Short posted under 45 min after the same
   channel's previous one passed 11 of 22 (50%), against 30 of 45 (67%) with 45 min or more. Inside each hour band
   (00-05 UTC vs later, 12-15 batch left out) the gap shows the same direction: 57 vs 76% and 33 vs 67%. The sample
   is small, so this is a likely effect, not a proven one. On 12-15, 15 posts gave 5 winners; on 12-16, 6 posts gave 4.
   Best hours are 00-05 UTC (69% pass) vs 12-17 UTC (43%).
7. **Formats.** guess3 (12-16): 4 of 6 passed, including the best Short ever (crocodile 1,989). The classic chant
   with the new stretch-keyword titles (12-17) is weak at ~10 h (222-356, plus "Is pizza the same word..." at 4 and
   "Pineapple is ananas..." at 2); judge it at 24 h before changing anything. The "Can you learn 9 X words" duo
   batch: 4 of 10 passed, and the last five in a 54-minute burst all failed.
8. **Audience.** Ten Tongues: Indonesia, US, Philippines, Pakistan, India, Italy. Explain channels are 60-75% US. 13-17
   year olds are 14-27% of viewers. YouTube search brings 2,794 Ten Tongues views ("how to say X"), the only
   non-feed source of any size. Facebook and Instagram views do not count toward the owner's target.

### What 1M per video would take, honestly

Published numbers on seed audiences and thresholds come from tool vendors, not YouTube (see sources). YouTube's own
statement (Todd Sherman, Creator Insider) says only that a Short is shown to a seed audience and either widens or
tapers off depending on how it does. The consistent pattern in the vendor data: each wave needs a higher stayed rate
(roughly 60-70% for a second wave) and real engagement, and loop-heavy categories now average 116% viewed (wellness, Q2
2026). We are at 40-55% stayed, 65-75% viewed, and zero shares. **1M per video is not reachable in weeks.** What is
reachable: if stayed reaches 0.55-0.6 and Shorts start getting shares, the first 10k Short within 2-4 weeks (new-channel
base rate 21% per Short) and the occasional 50-100k after that. Ten Tongues is the most likely place, because it
already passes the first gate 61% of the time.

### Ranked plan

| # | Change | Why (data) | Expected | Cost | Effort |
|---|---|---|---|---|---|
| 1 | First second = the payoff in motion: frame 0 already shows the object/answer moving plus the question text, no plate/title card, spoken hook done by 1.5 s (explain hook allowed up to 3.9 s now) | stayed >= 0.40 passes 74%, < 0.40 passes 13% | gate rate up; a second wave needs stayed ~0.6 | $0 (prompt + render rules on shorts-test) | 1-2 days, engine session |
| 2 | Share/comment triggers: guess3 quiz as the Ten Tongues default if it holds at 24-48 h; end every Short on a question the viewer answers in the comments ("which one did you get?"), with the answer revealed at the loop point | 0.13 shares per 1,000 views; guess3 has the only near-2k | the signal for wave 2 | $0 | small |
| 3 | **Spacing:** at least 60 min between YouTube Shorts of one channel (implemented, setting `yt_min_gap_minutes`) | 50% vs 67% gate pass | +1 winner/day on Ten Tongues | $0 | done, needs go |
| 4 | Reallocate explain budget: pause the automatic explain engine on Escape Velocity, Hidden Powers, Islam Heritage and Where It All Began (1 of 20 since 12-15). Spend the ~$1.4/day on acted, golive-style Shorts for World in Numbers ("how many X fit in Y": 1,421 / 1,307 / 726 / 727) and How It Works Drawn | hand-built acted 10/12 vs automatic 1/20 | same budget, ~5x the gate passes | $0 net | settings + engine work |
| 5 | Ten Tongues timing: 6-8 Shorts/day, 00-06 UTC first, 60 min apart (`lab_channel_daily_max`) | 15 posts gave 5 winners, 6 gave 4; 00-05 UTC 69% vs 12-17 UTC 43% | same views for less budget | saves budget | settings only |
| 6 | Judge every change with `scripts/shorts_gate_report.py`: gate pass rate and stayed, not raw views | raw views hide the two-outcome pattern | faster, more honest loop | $0 | done |
| 7 | Search tail for Ten Tongues: titles keep the plain "how to say X in Y" phrase | YT_SEARCH 2,794 views, the only non-feed source | small, steady | $0 | small |

Not recommended: more posts per day on the same template (YouTube's July 2026 inauthentic-content clarification
targets near-identical template videos at channel level; the 12-15 burst also did worse), or paid tools.

### Implemented (branch `claude/growth-2026-12-17`, from main; not live)

- `scripts/publish_lab_short.py`: setting `yt_min_gap_minutes` (number or `{"<key>": n, "default": n}`; absent/0 = off,
  so merging changes nothing until the setting is set). If the channel's previous YouTube Short went (or is scheduled
  to go) public less than the gap ago, YouTube goes up now as private with publishAt = max(previous + gap, now + 61 min).
  The 61-minute floor exists because `_youtube_publish` re-slots anything under one hour onto the calendar. Reels
  still post at once. The content id goes into `schedule_pinned_<key>` (last 50) so sync's schedule compression
  leaves it alone. `mark_published_now` is skipped for these rows, so publish_at stays the slot. Tests:
  `tests/test_lab_spacing.py`.
- `scripts/shorts_gate_report.py` (read-only): per-channel first-gate pass rate, median/max views, median stayed,
  pass rate by stayed >= 0.40, and the pass rate by gap per channel. Tests: `tests/test_shorts_gate_report.py`.
- Owner go needed: merge the branch, then `yt_min_gap_minutes = {"tentongues": 60, "default": 60}`. Rollback: set it
  to 0. Judge after 4 days: Ten Tongues gate pass rate (target >= 67%) and Shorts per day unchanged.

Sources: vidIQ first-10-videos study (vidiq.com/research/youtube-first-10-videos-study), onlinemarketing.de on
Todd Sherman's seed-audience explanation, TechCrunch 2026-07-20 and Tubefilter 2026-07-13 on the inauthentic-content
clarification, eMarketer/Dash Social Q2 2026 (wellness Shorts 116% viewed), vendor guides (vidIQ, joyspace) for
the 60-70% viewed figures (unverified, not from YouTube).
