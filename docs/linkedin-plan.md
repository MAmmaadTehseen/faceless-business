# LinkedIn plan (draft, 2026-12-15, nothing built yet)

## Recommendation
- Start with ONE LinkedIn Page, "Plainsight Media", posting ONE video a day: the best fitting Short of the day from AI Shift, World in Numbers, How It Works Drawn or Escape Velocity. Do not make 8-10 Pages.
- The big blocker is not code. LinkedIn only gives Page-posting API access to a "registered legal organization" with a verified business email, website and privacy policy. Personal emails fail. If Ammaad has no registered business, this plan stops at step 1.
- Native vertical video (uploaded to LinkedIn), with the hub article link in the text when one exists. Max 1 post a day, kill switch on by default, stop everything on the first auth/lock error.
- Kids cartoons (Leo & Mia, Biscuit & Pepper) and Islam Heritage stay off LinkedIn. Ten Tongues, Hidden Powers, Where It All Began: maybe later, only via the umbrella Page.

## Which channels fit LinkedIn
| channel | fit | why |
|---|---|---|
| aishift | yes | AI tools at work, the core LinkedIn topic |
| worldinnumbers | yes | prices, countries, data: shareable at work |
| howitworksdrawn | maybe | explainers do OK; less "work" angle |
| escapevelocity | maybe | science/tech news audience exists |
| whereitallbegan, hiddenpowers, tentongues | weak | trivia/learning; fine as an occasional umbrella post |
| islamheritage | no | religious content, strict reply rules, not a professional feed |
| leomia, pets | no | kids cartoons, wrong audience |

Why one Page, not ten: LinkedIn Pages must "accurately reflect the identity of the Organization" and be used only "to identify and promote your own Organization"; LinkedIn "reserves the right to remove any Page ... at any time without notice" (Pages Terms). Page creation is rate limited "to help prevent spam". Ten near-identical auto-posting Pages under one person is the same pattern that got 5 of 7 Instagram accounts locked. One Page for the real brand (Plainsight Media, which already runs the hub) is honest and low risk. If AI Shift does well after 60 days, it can get its own Page later (a second Page means a second app verification, see below).

## What the owner must do (short steps)
1. Decide: is there a registered business (e.g. SECP-registered company or sole proprietor with NTN) to name as the organization? If no, stop here and tell me; the API route is closed.
2. Make a business email on the own domain, e.g. hello@ammaad.online (free with the domain's mail forwarding / Zoho free plan). Gmail will not pass.
3. Make sure your personal LinkedIn profile has at least 2 connections and is older than 1 day.
4. Create the Page "Plainsight Media": https://www.linkedin.com/company/setup/new/ (website https://hub.ammaad.online, logo from hub/public).
5. Create the app: https://www.linkedin.com/developers/apps/new . Name must not contain "Linked" or "In". Pick the Plainsight Media Page. Add privacy policy URL https://hub.ammaad.online/privacy.
6. Verify the app from the Page (super admin): app Settings tab > "Verify", then approve within 30 days. Help: https://www.linkedin.com/help/linkedin/answer/a1669245
7. In the app's Products tab request "Community Management API" (Development tier). It must be the only product on that app. Use case: "Page Management: post our own videos to our own Page".
8. Wait for LinkedIn's email. If rejected, a new app is needed (you cannot re-apply with the same one). Tell me the result.
9. When approved, run `python scripts/linkedin_auth.py url` (to be written), open the link, approve, paste the redirect back. Then run `bash scripts/set_channel_secrets.sh linkedin` to copy secrets to GitHub.
10. Once a year (refresh tokens last 365 days) redo step 9; a Jarvis to-do will remind you 14 days before.

## What the code will do
- New module `pipeline/publish/linkedin.py`, every request through one `_li_call()` (same idea as `meta._ig_call`).
- Hook: in `pipeline/sync.py`, right after `follow_youtube_to_reels(...)`, a new `follow_youtube_to_linkedin(db)` runs once per sync (every 6 h), not per channel. It looks at lab Shorts (ids with `-lab-`) from channels in setting `linkedin_channels` that went public on YouTube in the last 48 h, picks ONE (highest views so far, ties: has a hub article), restores the media file from the homelab/AWS store (`meta.fetch_media`), uploads it and posts.
- Record: a `publications` row with `platform='linkedin'` (no migration: the column is free text and `unique(content_id, platform)` blocks double posts). Before posting, read the Page's last 10 posts (`GET /rest/posts?q=author`) and skip if the same title is already there (same guard as `meta.find_recent_reel`).
- Upload: Videos API `initializeUpload` (owner = organization URN) > PUT 4 MB parts > `finalizeUpload` > poll until `AVAILABLE` > `POST /rest/posts` with `content.media`. Headers `Linkedin-Version: <YYYYMM>` and `X-Restli-Protocol-Version: 2.0.0`; keep the version in one constant and bump it before each version sunsets (202601 sunsets 2027-01-15).
- Settings (all in the settings table):
  - `linkedin_paused` (default **true**; owner flips to false after the first manual test)
  - `linkedin_channels` (default `["aishift","worldinnumbers","howitworksdrawn","escapevelocity"]`)
  - `li_max_posts_per_day` (default 1 for the whole Page), `li_min_gap_hours` (default 20)
  - `li_post_hour_utc` (default 06:00-09:00 UTC window = morning in Europe, afternoon in Pakistan; only post inside it)
  - `li_locked` = {at, reason} circuit breaker
- Circuit breaker: HTTP 401, 403 ACCESS_DENIED, revoked/expired refresh token, or any "restricted/suspended" text sets `li_locked`, adds Jarvis to-do `li-locked` with the Page admin URL, and makes no more LinkedIn calls until the owner deletes the setting. 429 = skip until tomorrow (limits reset at UTC midnight), no retry storm.
- Over a limit raises `LinkedInSkip`: no failed row, the next sync tries again while the Short is under 48 h old.
- No comments, likes, reshares, follows, DMs or auto-replies on LinkedIn in v1. Posting only. (Reading comments would add LinkedIn's 48 h member-data storage rule; not worth it now.)
- Token refresh: each run exchanges the refresh token for a fresh 60-day access token in memory only (`POST https://www.linkedin.com/oauth/v2/accessToken`, grant_type=refresh_token). `pipeline/health.py` gets a LinkedIn check (token valid, days left on the refresh token, Page admin role via `/rest/organizationAcls?q=roleAssignee`).
- Tests: mocked HTTP only, like the Meta tests. Nothing runs on the laptop; first real post is a manual `workflow_dispatch` with `linkedin_paused` still true and a `--force-one` flag.

## Post format
- Native vertical MP4 (our 1080x1920 Shorts). Verified limits: 3 s to 30 min, 75 KB to 500 MB via Videos API; Page help lists aspect ratio 1:2.4 to 2.4:1, so 9:16 is allowed. Upload the Short's SRT as captions (English only is supported; skip for Ten Tongues).
- Text (`commentary`), plain and short, no model call (reuse `pipeline/publish/captions.py`):
  - line 1: the question/hook title
  - line 2-3: one or two checked facts from the Short, with the source name
  - "Full story: <hub article url>" only if the article is live
  - "From <channel name>, part of Plainsight Media." (honest attribution)
  - 3 hashtags max from channel.json `hashtags`; no "while you sleep"/income claims (same `BANNED_TITLE` check)
- No AI-face or voice-clone content on LinkedIn (their rule bans synthetic media showing a real person doing/saying things they did not, unless clearly disclosed).
- Later option (not v1): an article/link post (`content.article` needs our own title, description and an uploaded thumbnail image; LinkedIn does not scrape the URL).

## Secrets (GitHub Actions + local .env, owner only)
- `LINKEDIN_CLIENT_ID`, `LINKEDIN_CLIENT_SECRET` (the app)
- `LINKEDIN_REFRESH_TOKEN` (365-day token of the owner's member account)
- `LINKEDIN_ORG_ID` (number from the Page admin URL, linkedin.com/company/<id>/admin)
- Mapped in `sync.yml` and `health.yml` only. Never printed, never stored in the DB (only `li_token_refreshed_at` date).

## Open questions
1. Does Ammaad have, or want, a registered business? Without it, LinkedIn will very likely reject the request. Fallbacks: (a) post manually from the phone once a day (Jarvis daily chore with the file link); (b) the open "Share on LinkedIn" product (`w_member_social`) posts to his personal profile only, not a Page. He wanted Pages, so ask before using (b).
2. Is the hub live again? (Vercel blocked until 2027-01-11; the AWS deploy is new.) LinkedIn review checks the website and privacy policy, so it must load.
3. Do refresh tokens come with the Development tier? LinkedIn says "approved Marketing Developer Platform partners" get them. If not, the access token lasts 60 days and the owner re-approves every ~55 days (Jarvis reminder).
4. Is Development tier (500 calls/app/day) enough forever? One post is about 10 calls, so yes; Standard tier needs a screen recording and is not needed.
5. Will LinkedIn approve an internal "post to our own Page" tool (no outside customers)? The docs describe Page Management for "clients"; not stated either way.
6. Does LinkedIn limit or label auto-posted/AI-made video on Pages? I found no official page on this; check again before going live.

## Sources (checked 2026-12-15)
- Community Management overview, tiers, rate limits: https://learn.microsoft.com/en-us/linkedin/marketing/community-management/community-management-overview
- App review (legal org, business email, Page verification, re-apply rules): https://learn.microsoft.com/en-us/linkedin/marketing/community-management-app-review
- Quick start (Page > app > Products): https://learn.microsoft.com/en-us/linkedin/marketing/quick-start
- Posts API (w_organization_social, roles, video/article/document posts): https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/posts-api
- Videos API (3 s-30 min, 75 KB-500 MB, MP4, 4 MB parts): https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/videos-api
- Page roles / organizationAcls: https://learn.microsoft.com/en-us/linkedin/marketing/community-management/organizations/organization-access-control-by-role
- Refresh tokens (60-day access, 365-day refresh): https://learn.microsoft.com/en-us/linkedin/shared/authentication/programmatic-refresh-tokens
- Rate limits (daily, reset UTC midnight, shown in app Analytics): https://learn.microsoft.com/en-us/linkedin/shared/api-guide/concepts/rate-limits
- Restricted use cases (no fake/headless accounts): https://learn.microsoft.com/en-us/linkedin/marketing/restricted-use-cases
- Share on LinkedIn (personal profile only): https://learn.microsoft.com/en-us/linkedin/consumer/integrations/self-serve/share-on-linkedin
- Create a Page: https://www.linkedin.com/help/linkedin/answer/a543852 ; troubleshooting (2+ connections, 1-day-old account, rate limit): https://www.linkedin.com/help/learning/answer/a726850
- App-to-Page verification (permanent, one Page per app): https://www.linkedin.com/help/linkedin/answer/a548360
- Page video specs: https://www.linkedin.com/help/linkedin/answer/a1311816
- Pages Terms: https://www.linkedin.com/legal/l/linkedin-pages-terms ; User Agreement 8.2: https://www.linkedin.com/legal/user-agreement ; Professional Community Policies: https://www.linkedin.com/legal/professional-community-policies
