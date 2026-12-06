# AI Shift Daily: wiring plan for the main repo (2026-12-06)

Status: **plan + draft code only, nothing deployed.** The Shorts engine lives on `shorts-lab`
(`lab/aishift/`, channel config `lab/explain/channels/aishift/`). The pieces below live on `main`
and are drafted in `docs/research/aishift-drafts/` (same paths as they would have on main).

## 0. What already exists (shorts-lab)
- `lab/aishift/sources.py`: watcher. Official feeds only (OpenAI news + release notes RSS, claude.com/changelog,
  platform.claude.com API release notes, code.claude.com changelog.md, GitHub releases via api.github.com for
  openai/codex and google-gemini/gemini-cli, Google AI blog, DeepMind blog, Hugging Face blog). robots.txt read
  first (github.com disallows `/*.atom`, so we use the REST API instead), each feed at most every 6 h, ETag /
  Last-Modified, dedupe by canonical URL + normalised title. Evergreen how-to fallback: `lab/aishift/evergreen.json`.
- `lab/aishift/daily.py --id <id>`: pick (cheap model) -> facts with **verbatim quotes checked against the official
  page** + claim rules (no price/plan/date/region/"free"/"everyone" unless the quote says it; keeps
  "beta"/"rolling out") -> two fact checks -> explain beats/render/judge (+1 repair) -> Instagram copy ending
  "Comment KEYWORD for the link." Writes `out/aishift/<id>/{youtube.mp4, instagram.mp4, data.json, go_page.json,
  result.json, costs.json}`. `go_page.json` is exactly one `go_pages` row (below).

### Samples (2026-12-07, real items, files in `out/aishift/`, git-ignored)
| Short | Source | Judge | Cost |
|---|---|---|---|
| Claude is now on Apple Watch (WATCH) | claude.com/changelog, 1 Dec 2026 | 80 | $0.18 |
| What are ChatGPT's dots? (DOTS) | openai.com, 2 Dec 2026 | 77 | $0.24 |
| Claude Science rolling out inside Claude (SCIENCE) | claude.com/changelog, 2 Dec 2026 | 76 | $0.25 |

All three needed the one automatic repair. Total spent including failed attempts while the rules were tuned: $1.89.
Expect ~$0.20-0.30 per passing Short, more on days a topic is dropped; budget it at $0.35 x 15/month = ~$5.
Known gaps (engine follow-ups): visuals are generic (same laptop/folder icon for several seconds); a quote card's
outline briefly ghosts during the crossfade (shared explain engine); `deterministic_frame` failed once under load.

## 1. Database (draft `supabase/migrations/019_go_pages.sql`)
- `go_pages`: slug (pk), channel, keyword, title, summary (3 lines), how_to_try, who, official_links, sources
  (url + quote + publisher), source_date, as_of, not_affiliated, content_id, youtube_id / ig_media_id /
  fb_video_id, correction, published, timestamps. RLS on, service role only (hub reads server-side, like articles).
- `private_replies`: (platform, comment_id) primary key = **one DM per comment, ever**; status sending/sent/failed.
- After applying: `python3 scripts/check_rls.py` (AGENTS.md rule).

## 2. Production + publishing (main)
1. `daily-shorts.yml` gets an `aishift` job every 2 days (owner decision; do not edit the workflow from the lab
   branch). Runs `lab/aishift/daily.py`, budget like the explain channels (~$0.25-0.45 per Short, see samples).
2. The lab publisher uploads `youtube.mp4` to YouTube (description already carries the hub link
   `?utm_source=yt_desc`, the "as of" date, the official URL and the not-affiliated line) and `instagram.mp4`
   as the Reel / Facebook Reel. Caption for IG/FB: description + "Comment KEYWORD for the link".
3. After upload it upserts `go_page.json` into `go_pages` with `youtube_id`, `ig_media_id`, `fb_video_id` and
   `published = true`. The DM step only ever links to a published page.
4. YouTube has no DMs: pin a first comment "Official links: hub.ammaad.online/go/<slug>" (existing first_comment code).

## 3. Hub page `/go/<slug>` (drafts `hub/src/app/go/[slug]/page.tsx`, `hub/src/lib/go.ts`)
- Shows: date line ("As of 6 Dec 2026 · official page dated 4 Dec 2026"), title, the 3-line summary, how to try,
  who gets it (only as the source says), **official links** (filtered again to company domains), the embedded
  Short, sources with their verbatim quotes, the "Independent channel, not affiliated with any AI company" line,
  3 related go pages, and a correction banner when `correction` is set.
- No logos, no screenshots, no affiliate links. ISR 600 s like articles.
- Tracking: `hub/public/t.js` sends `utm_source` from the query string, so the DM link uses `?utm_source=ig_dm`
  (`fb_dm`, `yt_desc`, `bio`). The brief said `?src=ig_dm`; either change t.js to
  `utm_source: q.get('utm_source') || q.get('src')` (one-line change) or keep `utm_source` as drafted.
  Click-outs to the official links are already logged as `click` / `external` with the href.
- `hub/src/app/api/t/route.ts`: add `'aishift'` to the `channels` allow-list (else `channel` is stored as null).
- Add `/go/<slug>` URLs to `sitemap.ts` once pages exist.

## 4. Comment -> DM step (draft `pipeline/publish/private_reply.py`, tests `tests/test_private_reply.py`)
Hook into `pipeline/comment_poll.py` (10-minute job) right where new comments are fetched:

```python
# poll_instagram(): after computing `grown`
groups = [(m, meta.ig_comments(m)) for m in grown]
sent = []
for mid, rows in groups:
    private_reply.handle(db, channel, "instagram", mid, rows, sent=sent)
return _store(db, "instagram", groups)
# poll_facebook(): same with "facebook" and video ids
```
- Matches the keyword as its own word in a short comment (<= 80 chars), top-level viewer comments only, within
  7 days, not our own account. One `POST graph.instagram.com/v21.0/me/messages` with `recipient.comment_id`
  (Facebook: `POST /<page id>/messages`). Text: `Here's the link: https://hub.ammaad.online/go/<slug>?utm_source=ig_dm`.
- Ledger row is written **before** the API call (claim), so a crash can never double-send; failures are not
  retried (Meta allows one private reply per comment). Cap 100 DMs per run (Meta limit is 750/hour).
- The comment is marked `reply_status = skipped` so `engage` does not also pay for a model reply to "WRIST".
- Off by default: setting `private_replies_enabled` must be JSON `true` (owner turns it on after the first test).
- Tests use a fake DB + mocked HTTP; they pass against the current `pipeline` package
  (checked by copying them in temporarily; 3 passed).

## 5. Order of work on main (one PR each, small)
1. Migration 019 + RLS check.
2. Hub `/go/[slug]` + `lib/go.ts` + t.js/route.ts allow-list + sitemap.
3. `private_reply.py` + comment_poll hook + tests (setting off).
4. Publisher: upsert go_pages after upload, IG caption with keyword, pinned YouTube comment.
5. Owner turns on `private_replies_enabled` after one manual test comment on the first Reel.

## 6. Owner checklist (cannot be done by an agent)
- Check handle availability: YouTube `@aishiftdaily`, Instagram `aishift.daily` (fallbacks: `@aishift.daily`,
  `@getaishift`, `@aishiftnow`). No brand names (Claude/ChatGPT/GPT/OpenAI/Anthropic/Gemini) in name or handle.
- Create the YouTube channel, Instagram professional account and Facebook Page "AI Shift Daily"; bio line:
  "Independent channel, not affiliated with any AI company." Then update `lab/assets/endcard.json` (handles on the
  end card are placeholders until then) and the channel config on main.
- YouTube OAuth for the new channel (`scripts/youtube_auth.py ... aishift`), Actions secrets `*_AISHIFT`.
- Instagram: log in through our existing Instagram Login auth URL (it already requests
  `instagram_business_manage_messages` + `manage_comments`); save `IG_ACCESS_TOKEN_AISHIFT`, `META_IG_USER_ID_AISHIFT`.
  In the Instagram app: Settings > Messages > allow message requests / connected tools ("Allow access to messages").
- Facebook Page token **with `pages_messaging`** (plus the usual page scopes) via Graph API Explorer ->
  `scripts/meta_page_env.py`; save `META_ACCESS_TOKEN_AISHIFT`, `META_PAGE_ID_AISHIFT`.
- Approve the budget line (every 2 days, ~$5-7/month) inside the $95 Shorts budget.
