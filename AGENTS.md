# AGENTS.md — handoff for any coding agent (Codex, Claude, human)

Read this first. It is the single source of truth for state that is not obvious from the code.
Owner: Ammaad (Pakistan). Budget: ~$100/month Claude API credits, nothing else paid.

## What this is
A fully automated faceless content business: three YouTube channels, each with its own
Instagram account and Facebook Page, plus (planned) one hub Facebook Page and one blog site.
Python pipeline runs on GitHub Actions; Next.js dashboard at https://faceless.ammaad.online and hub at
https://hub.ammaad.online, both built for Vercel Hobby (read "Vercel CPU rules" before touching either app or any scheduled job).

| key | channel | niche | voice (Kokoro) | accent RGB | schedule (UTC) |
|---|---|---|---|---|---|
| futurework | Future Work Explained | AI and the future of work | am_michael | 251,191,36 | Mon/Wed/Fri 06:00 |
| tradewinds | Trade Winds Report | global power and economics | bm_george (lang b) | 231,196,122 | Tue/Thu/Sat 11:00 |
| escapevelocity | Escape Velocity | space and frontier science | af_heart | 34,211,238 | Mon/Thu/Sun 16:00 |
| tentongues | Ten Tongues | one English word a day in ten languages | af_bella (+ per-language Kokoro/Piper) | 167,139,250 | daily 07:00 long, Shorts 09:00-18:00 |

Per-channel config lives in `channels/<key>/channel.json`, persona in `beliefs.md` + `style.md`,
shared formulas in `persona/formulas.md`. Brand assets in `assets/brand/<key>/` (regenerate: `python scripts/brand.py all`).

## Run it
```
uv venv .venv --python 3.12 && .venv/bin/pip install -r requirements.txt   # system python has no pip
cp .env.example .env                                                      # fill keys; never commit .env
DB_BACKEND=sqlite TTS_BACKEND=edge .venv/bin/python -m pipeline.run_all --dry-run --channel tradewinds
.venv/bin/python -m pipeline.run_all --publish --privacy private --channel futurework
```
Flags: `--dry-run --placeholder --publish --no-publish --privacy X --count N --resume <id> --channel <key>`.
Publishing refuses placeholder footage. Content ids are `<channel>-<date>-<slug>`.

Cloud: `gh workflow run produce.yml -f channel=<key> -f privacy=private`. Workflows: produce (3 crons,
one per channel), shorts (daily 09:30 UTC, all three channels), sync (6h), engage (6h), optimize (daily), review (weekly).

Resume a QA-blocked cloud render within its artifact's 3-day retention. QA runs again before
publishing; the channel is inferred from the content id and the long video is not re-rendered:
```bash
RESUME_ID='<content-id>' ARTIFACT_RUN_ID='<original-github-run-id>'
gh workflow run produce.yml -f resume_id="$RESUME_ID" -f artifact_run_id="$ARTIFACT_RUN_ID" -f privacy=private
```
Add `-f rerender=true` to rebuild the long video and Shorts from saved scripts/shot queries (`--resume <id> --rerender` locally); retained narration is reused.

## Hard rules (do not break)
- Secrets only in local `.env`, GitHub Actions secrets, Vercel env. Never print them, never commit them.
- TTS on GitHub runners must be Kokoro (`TTS_BACKEND=kokoro`); edge-tts is blocked from datacenter IPs.
  Install CPU torch from the PyTorch CPU index before `kokoro`, or uv pulls CUDA wheels and times out.
- Claude structured-output schemas: no `minItems` > 1, no `maxItems`; put limits in the prompt.
- YouTube Analytics API has no impressions/CTR; the `ctr` column holds averageViewPercentage and the
  optimizer compares views/day to the channel median.
- `containsSyntheticMedia` is per channel: channel.json `synthetic_media` (default false since 2026-11-17: a generic TTS narrator over real stock footage is not a realistic fake under YouTube's disclosure rule). A clone of the owner's OWN voice needs no label (YouTube Help 14328491 lists "cloning one's own voice to create voiceovers or dubs" as exempt; owner 2026-12-23); anyone else's cloned voice or face must set it true. `scripts/remove_ai_label.py` clears the label on past uploads. Google lifted the forced-private rule for API uploads on 2026-11-02 and closed our compliance case on 2026-11-13 (no audit needed, quota unchanged). `publish_privacy` is `public`: uploads go up private with `publishAt` and YouTube makes them public at the scheduled slot.
- Titles: `BANNED_TITLE` regex in `pipeline/script.py` blocks income/medical/"while you sleep" claims. Keep it.
- Two placeholder Shorts already on YouTube are intentionally kept (status `killed` in DB). Do not delete.
- Budget guard stops at the `monthly_budget_usd` setting (default $100, set on the Automation page) (`CostGuard` in `pipeline/common.py`). Every Claude call logs to `costs`.
- Instagram uses the "Instagram API with Instagram Login" (graph.instagram.com, `IG_ACCESS_TOKEN_<KEY>` 60-day user token,
  refreshed by sync into the settings table as `ig_token_<key>`); Facebook Pages use graph.facebook.com with `META_ACCESS_TOKEN_<KEY>`.
  No Page-to-Instagram link is required. Reels publish only when publish_privacy is public.
- YouTube's 2026 inauthentic-content rule: channels must stay distinct (voice, style, persona, schedule).

- Each long video requests four distinct-angle Shorts (channel `shorts_per_long: 4`); each Short gets its own QA including vision on real footage.
- YouTube quotas are shared across channels in two independent daily buckets keyed on Google's reset day (midnight America/Los_Angeles = 08:00 UTC; migration 016, `quota_day()` in `pipeline/publish/quota.py`; UTC keys before 2026-11-17 caused quotaExceeded before 08:00 UTC):
  `youtube_uploads_per_day=100` (one per videos.insert attempt, with 2 reserved for retries),
  and `youtube_quota_units_per_day=10000` (50 per thumbnail/update/reply, with 1000 reserved
  for sync/engage reads). Atomic reservations check both buckets and retain failed/uncertain
  attempts; uploads do not consume general units. Queueing is quota-only: uploads proceed
  immediately when both buckets have room, even with other queued or recent publications;
  the calendar controls publish_at, not when files upload. Uploads queue only when a bucket
  cannot reserve capacity. Sync drains each channel oldest-first every 6h and stops on quota
  exhaustion. Unrestorable media or other raised drain errors increment drain_attempts in
  the publication error JSON; the row stays queued until its third failure, then becomes
  failed. Drain continues past these rows so later uploads are not starved.
  Run `python -m pipeline.sync --drain-only --channel <key>` to drain without other sync work.
  Public Meta Reels still publish immediately.
  Queued files live on the home-server store under `youtube-queue/` (see "Media off Supabase (2026-11-30)"), so fresh runners can drain them.
  Apply migration 004 then `supabase/migrations/010_quota_uploads.sql` before deploying;
  migration 010 is required for existing databases as well.
  The dashboard's `youtube_quota_units_per_day` field stays; `youtube_uploads_per_day` exists
  as a setting. TODO for the next dashboard job: add its dashboard field.
- `python -m pipeline.shorts_daily --channel <key>` produces one standalone Short daily using the
  channel persona/voice, 14-day topic avoidance, and CostGuard estimate $0.30; supports `--dry-run`,
  `--placeholder`, `--no-publish`, `--privacy`. `.github/workflows/shorts.yml` runs all channels at 09:30 UTC.

**Publish schedule.** All slots are UTC and at least one hour after scheduling time.
Long videos take the next available channel cron slot shown in the table above, skipping
occupied long-video days. Four child Shorts run on the four following days, one per day
at `channel.json` key `shorts_hour_utc` (defaults: futurework 13, tradewinds 15,
escapevelocity 18). Standalone Shorts use `daily_short_hour_utc` (default 20 for every
channel). `shorts_per_long` is set to 4 in all three channel configs (Channel fallback: 2). Taken slots are skipped and a maximum of three
YouTube publications per channel per UTC day pushes overflow forward; long videos still
use their next cron day. Live and queued publications occupy slots; failed rows do not.
The cron days/hours are fixed by channel in the scheduler and match `schedule.days` and
`schedule.utc_hour` in channel.json; those schedule fields are not scheduler overrides.
Backlog brake (2026-11-25): fresh `run_all --publish` runs skip (run status `skipped`) while the
channel's last scheduled non-public long video is more than channel.json `max_long_backlog_days`
(default 14) away (`long_backlog_days()` in `pipeline/publish/__init__.py`). Resume, rebuild,
dry-run, bank and words runs are not braked; setting `production_backlog_brake_enabled` = false turns it off.

## Current state (2026-10-29)
Done: pipeline end to end (one private long video + 2 Shorts on Future Work), Supabase schema + channel
migration applied, dashboard live with owner/reviewer roles and channel switcher, three YouTube channels
created and branded, `YT_REFRESH_TOKEN`, `_TRADEWINDS`, `_ESCAPEVELOCITY` in `.env`, Facebook Pages for
all three, Instagram profiles branded, Meta app has all needed permissions.

Open, in order:
1. GitHub secrets still lack `YT_REFRESH_TOKEN_TRADEWINDS` and `YT_REFRESH_TOKEN_ESCAPEVELOCITY`
   (owner must run `gh secret set` from `.env`; agents are not allowed to). Until then only futurework can publish from the cloud.
2. Meta: DONE 2026-10-29 via Instagram Login API. Owner must sync IG_ACCESS_TOKEN_<KEY> + META_IG_USER_ID_<KEY> + IG_APP_ID to GitHub secrets.
3. YouTube API compliance audit + quota form SUBMITTED 2026-10-29 (project 6170817069, 10k general + 16k videos.insert/day;
   reviewer login `reviewer` / `DASHBOARD_REVIEWER_PASSWORD`). Awaiting Google's email reply. Evidence in `docs/evidence/`.
4. Hub: Plainsight Media implemented in `hub/` (Next.js 15, ISR, server-only Supabase reads),
   with channel pages, Markdown articles, YouTube embeds, about/privacy pages. `pipeline/article.py`
   converts long scripts via Claude after successful YouTube upload; dry runs create fixture articles without API calls.
   Owner: run `supabase/migrations/003_articles.sql`, create a Vercel project with root `hub`,
   add SUPABASE_URL + SUPABASE_SERVICE_KEY, and CNAME hub.ammaad.online to Vercel's supplied target.
   Optional Facebook URL overrides are documented in `hub/README.md`; hub Facebook Page still needs creation.
5. Phase 2: TikTok (funnel only, no payout in Pakistan). X skipped.

## TODO (owner-approved, not started; give to Codex)
- Cleanup in progress (owner "A", 2026-12-05): delete the old-style backlog. `scripts/delete_old_backlog.py banked` (238 unreleased stockpile bundles, 1,293 content rows -> killed) and `youtube` (435 private videos parked at publishAt 2099, up to 140/day via `.github/workflows/cleanup-backlog.yml`). Keep this item until both report 0 left, then remove the workflow and this line.
- Owner (checked 2026-12-04 via channels.list status.longUploadsStatus): phone-verify World in Numbers and Where It All Began at https://www.youtube.com/verify (switch to the channel first; custom thumbnails fail until verified). All other 8 channels already show `allowed`.
- Owner (2026-11-19): verify Escape Velocity's phone at https://www.youtube.com/verify with the EV channel active (custom thumbnails are rejected until then; sync retries pending ones automatically). Then read Studio Reach (impressions, CTR, stayed-to-watch) for the other four channels via the channel switcher and log them in docs/growth-log.md.
- Growth (2026-11-16): Facebook Page tokens must carry `read_insights` (added to the app's Pages use case; regenerate the user token in Graph API Explorer with 11 permissions, exchange with `scripts/meta_token.py`, update `META_ACCESS_TOKEN_<KEY>` in `.env` + Actions secrets). Owner daily: reply to and pin comments, share each Reel to a Story, one Community post per long video. Re-measure with `scripts/growth_snapshot.py` on/after 2026-11-19.
- LinkedIn: one automated daily post per channel from its own Company Page, official API only (organization posting needs LinkedIn app approval; owner creates Pages and app first).
- Dashboard: live progress for runs in flight. Show each running produce/shorts job as a card with stage (ideate, script, voice, footage, render, QA, upload, article), percent done and an estimated time left based on median durations of past runs; progress bar on Content and home. Source: `runs` table rows (pipeline writes stage + timestamp per step) and/or GitHub Actions run status via /api/actions.
- Retry: failed YouTube uploads get re-queued with an attempt counter, max 3 tries across syncs (failed replies: done 2026-12-04).
- Hub: create the second Vercel project for hub.ammaad.online (root `hub`, include files outside root,
  SUPABASE_URL + SUPABASE_SERVICE_KEY) and the `hub` CNAME. Hub Facebook Page "Plainsight Media".
- Hub SEO owner setup: apply migration 009, configure Search Console verification and submit /sitemap.xml
  (see hub/README.md). Expect little organic traffic for 3-6 months on a new domain.
- Instagram token refresh warned "grant type not supported" on day 1; re-check after 2026-11-05 (tokens expire 2026-12-28).
- Owner: Instagram @tradewindsreport is locked behind a security checkpoint (since 2026-11-18); complete it in the Instagram app. Until then Trade Winds Reels and Instagram stats are skipped. (@escapevelocity cleared 2026-11-24.)

## Where things are
App icons generated by `scripts/icons.py` into `hub/public/` and `dashboard/public/`.
Hub first-party analytics: `hub_events` (migration 008); dashboard `/analytics` Hub tab.
`pipeline/` (common, db, ideate, script, tts, footage, render, thumbnail, shorts, qa, publish/{youtube,meta},
run_all, sync, engage, optimize, review) · `dashboard/` (Next.js 15, root dir on Vercel = `dashboard`) ·
`supabase/schema.sql` + `migrations/` · `scripts/` (youtube_auth, meta_token, brand) · `docs/setup/channel-setup-brief.md`
(full manual account-setup procedure) · `docs/privacy.html` (GitHub Pages privacy policy) · `.env.example` (every variable).

Blog writing rules live in `persona/blog-rules.md`; transferable video script writing rules live in `persona/formulas.md`.

## Hub SEO
Hub includes sitemap/robots, canonical and English alternate URLs, page metadata and Twitter cards, static shared OG artwork and dynamic article OG PNGs, Article/FAQ/Breadcrumb/Video JSON-LD, RSS (global and per channel), related and previous/next stories, next/image thumbnails and a tracked lite YouTube facade. URLs omit trailing slashes; `NEXT_PUBLIC_SITE_URL` defaults to https://hub.ammaad.online. Optional `GOOGLE_SITE_VERIFICATION` supports Search Console. Apply `supabase/migrations/009_hub_seo.sql` for sharing summaries and modification dates. New article slugs are at most 60 characters; existing URLs are preserved. Setup and verification instructions: `hub/README.md`.


## RLS regression check
Apply `supabase/migrations/011_rls_hardening.sql` as postgres after migrations 002–010.
Hosted postgres may lack ownership of managed Storage tables; migration 011 skips denied Storage changes with NOTICEs containing exact SQL to apply through Storage > Policies (storage policy UI), and the youtube-queue bucket must be set private in the dashboard when its update is denied.
Run `python3 scripts/check_rls.py` after **every migration**, with `SUPABASE_URL` and
owner-supplied `SUPABASE_ANON_KEY` exported in your shell. The script never reads `.env`
or uses a service key. Missing configuration exits 2; failed or unverified checks exit 1.
Set `RLS_MEDIA_OBJECT` to an existing bucket-relative media path (e.g. `channel/video.mp4`)
if automatic root listing cannot find a file, so the credential-free public GET is tested.
Only unique probe rows/objects are mutated; if access is unexpectedly allowed, check for
leftover `rls-probe-` data. Empty Storage lists/deletes can be successful HTTP responses
under RLS and are accepted only when they return no objects; this does not prove grants
are absent. Review database ACLs/policies as well. The anon check does not test the
`authenticated` role or discover live-only tables; the migration handles all public objects.

## Instagram cross-promotion (2026-11-05)
- Caption mentions are opt-in: shared setting `cross_mentions_enabled` must be JSON boolean
  `true` (default false). Owner must verify and fill `instagram_handle` per channel; blank
  handles are skipped and YouTube `handle` is never used as an Instagram identity.
- Config keys `cross_mention_keywords` + `cross_mention_line` select one sister account by
  deterministic title overlap, without Claude calls. Only Instagram captions change.
  Require three successful unmentioned Reels since the last mention (also at startup).
  Normal publishing and manual retries share the helper. Successful Instagram publication
  `error` may contain JSON `cross_mention` audit metadata; retain it on replay/maintenance.
- Collab support for Instagram Login remains unclear in official docs; no collaborators
  parameter, invitation automation or Collab feature is implemented. A stray
  `collab_posts_enabled` setting has no effect. Research, limits, caveats and owner setup:
  `docs/instagram-collab.md`. Serialize publishers per account for the approximate rate cap;
  mentions fail closed at 1,000 Short rows pending paginated history support.

## YouTube cross-promotion (2026-11-05)
- New uploads only, including queue drains. Shared settings `yt_description_links_enabled`
  and `yt_playlists_enabled` require JSON boolean `true`; both default false. No backfill.
- `pipeline/publish/youtube_promotion.py` reuses Instagram's word-boundary overlap scorer.
  Descriptions include an existing published hub article (parent article for child Shorts)
  and at most one overlapping sister's explicit `youtube_url` from channel.json. Missing
  URLs are skipped. Whole links are appended only when they fit the 4,900 UTF-8-byte
  pipeline limit; existing descriptions are not shortened to make room. URL checks
  prevent duplicate links. No model calls.
- After an article is saved, eligible newly uploaded long videos and child Shorts have
  their descriptions refreshed using `videos.list` (1 unit) and, only when changed,
  `videos.update` (50 units). Updates send only writable snippet fields; status is omitted,
  preserving privacy, synthetic-media disclosure and scheduled `publishAt`. Eligibility
  uses settings `yt_links_new_<video-id>` written only on new successful uploads while enabled.
- Each channel config has four `topic_playlists` (key, title, cross_mention_keywords).
  Only long videos with title overlap enter the best match, at most one playlist per
  video. Creation is lazy and PUBLIC since 2026-11-24, owner decision (50 units), insertion costs 50 units. IDs live in
  `yt_playlist_<channel>_<key>` settings; `yt_playlist_video_<video-id>` retains insertion
  attempts to avoid duplicates on uncertain failures. Serialize publishers per channel
  to avoid competing first-time playlist creation. Failed/uncertain optional operations
  are skipped, not automatically retried; they never fail publishing or article saving.
- All extra API calls use existing quota reservations and respect the general reserve;
  insufficient quota skips optional work. Initial description links cost no extra units.
- Owner: verify `youtube_url` and playlist keywords in each channel.json; ensure hub
  articles are publicly served at https://hub.ammaad.online/a/<slug>; enable either setting
  independently as a JSON boolean in existing settings storage. Review created private
  playlists in Studio and make them public when ready. No migration or new secrets needed.
  Turning settings on does not modify older uploads. Existing upload compliance rules apply.

## Publication incident recovery (2026-11-09)
- Pipeline publication writes must never send `status_changed_at`; migration 015's database
  trigger owns that field. Alert bookkeeping and webhook failures must not block core writes.
- OAuth refresh failures open a process-local circuit per channel (selecting the channel again
  does not reset it). Affected unstarted uploads queue with `reason: youtube_auth_expired`,
  without `upload_uncertain`. Produce/Shorts runs retain one safe re-authorisation diagnostic.
- Sync reconciles uncertain YouTube publications before draining. It reads the channel's uploads
  playlist using quota reservations, never `search.list`. A unique matching title with an upload
  timestamp compatible with the attempt restores its
  remote ID. An authenticated, complete scan with no matching title permits queueing only after
  24 hours from `attempted_at` (legacy fallback: publication `created_at`). Unknown age, ambiguous
  titles, incomplete scans and unavailable auth retain uncertainty and prohibit re-upload.
- Owner recovery: check Google Auth Platform > Audience publishing status (Testing can cause
  7-day refresh tokens); run `python scripts/youtube_auth.py steps <channel>` for exact commands.
  Explicit `futurework` correctly targets `YT_REFRESH_TOKEN`; other channel keys use uppercase
  suffixes. Tokens are saved locally, never printed. Only the owner updates Actions secrets.
- Owner: after re-authorising, run `python scripts/reconcile_uploads.py --dry-run` and review
  decisions before `--apply`; these commands never upload. Dry-run leaves publications/content
  unchanged but records consumed API read quota. Then sync can drain safely. No database migration
  is needed for these code fixes; apply pending migrations separately and run the RLS check.
- Weekly review keeps a seven-day `persona-review` artifact and pushes persona changes with
  fetch/rebase retries. Commit/push failures are nonfatal after a successful review.

## Lost queue media recovery (2026-11-10)
- Every new YouTube queue transition persists media before writing `queued`; storage
  failure must never produce a new queued row without recoverable media. Production
  upload claims also checkpoint media so uncertain outcomes remain recoverable.
- Artifact-free recovery: `gh workflow run produce.yml -f resume_id=<content-id> -f rebuild=true -f privacy=private`
  (`python -m pipeline.run_all --resume <id> --rebuild --publish --privacy private` locally).
  Rebuild uses DB production metadata, regenerates Kokoro narration and footage, renders
  and reruns QA. It makes no script, topic or article Claude calls. Existing remote IDs
  and uncertain-upload guards remain authoritative. Standalone daily Shorts are supported.
- Full long-video production metadata is retained as `rebuild_script` in `content.qa_notes`;
  daily Shorts retain `daily_script`. Legacy `paid_script` checkpoints are also accepted.
  Legacy narration-only `content.script` cannot recover absent shot queries/Short scripts;
  rebuild fails explicitly rather than inventing them or buying another script.
- `PYTHON_DOTENV_DISABLED=1 python scripts/recover_lost_media.py --dry-run` checks queued
  YouTube files through existing restore locations and prints one rebuild command per
  parent (or standalone Short). Requires explicitly exported Supabase configuration;
  never loads `.env`, never dispatches workflows. `--apply` only resets `drain_attempts`
  for unrestorable queued rows, retaining other error metadata and queue status.
- Shorts workflow artifacts now retain script/narration checkpoints even if validation
  fails before rendering. Run 42688434967 rejected 164/202-word daily scripts against
  the 120–160-word limit; keep validation and saved paid responses for owner correction.

## Model provider switching (2026-11-11)
- `Claude` remains the shared interface. `LLM_PROVIDER` defaults to `anthropic`;
  `lunaroute` requires environment-only `LUNAROUTE_API_KEY` and optional
  `LUNAROUTE_BASE_URL` (default https://gw.lunaroute.com). Never fall back across providers.
- LunaRoute uses Messages image blocks, prompted JSON + local schema validation and
  one repair; it receives no Anthropic beta/fallback/server-tool parameters.
- LunaRoute costs rows use model `lunaroute/<model>` and zero marginal USD, including
  repair and failed HTTP attempts. LunaRoute vision errors fail QA closed. CostGuard uses zero estimates but checks budget; the independent
  `LLM_MAX_CALLS_PER_CLIENT` default 100 counts requests/retries/repairs per instance.
- Research supplies ideation news and bounded HTTP source text. Only supplied sources
  may be cited. Saved scripts retain `supplied_sources`; article evidence URLs must
  belong to that list. Legacy scripts require verified source metadata first.
- Owner configures Actions variable `LLM_PROVIDER`, secret `LUNAROUTE_API_KEY`, optional
  variable `LUNAROUTE_BASE_URL`. Per-step overrides and public API sources/limits:
  `docs/llm-providers.md`. Owner-only comparison: `scripts/llm_compare.py`; do not run
  automatically or in tests. Tests mock model and source HTTP, never read `.env`.

## LunaRoute streaming (2026-11-12)
- Messages requests use SSE (`stream: true`) at the same `/v1/messages` endpoint.
  Text deltas only become output; thinking/pings count as activity. Require message_stop;
  merge usage/stop reason from message events. Keep fenced JSON, refusal/max_tokens
  handling and one schema repair. Non-SSE success retries with stream=false only.
- Connect timeout 10s, idle read timeout 120s, overall deadline 40 minutes across
  retries/repairs. Connection/stream failures retry once before completion, with
  attempt logging/cost rows; no provider fallback. Tests use mocked SSE only.

## Evergreen stockpile (2026-11-12)
- Owner-run `scripts/generate_evergreen.py --channel <key>` (LunaRoute only) creates
  60–80 deduplicated topics in `channels/<key>/evergreen.json` and durable
  `evergreen_topics_<key>` settings. Durable per-topic used markers avoid runner repeats.
  Generation was not run by the coding agent; owner must populate inventories first.
- `pipeline.run_all --bank --channel <key>` requires real footage, passed long QA and
  every child Short that passed QA (failed children remain qa_failed with findings); `pipeline.shorts_daily --bank` banks a standalone Short.
  No publications or published hub article are created. Prepared article + release
  manifest/media go to app-created private Google Drive folders; complete bundles become
  `banked` atomically. IDs/checksums/checkpoints live in `qa_notes.stockpile`. No migration.
- Drive uses only drive.file, `GDRIVE_REFRESH_TOKEN` + existing YT client credentials.
  Owner: `scripts/youtube_auth.py url drive`, then `token "<redirect>" drive`; token saved
  locally, never printed. Owner alone sets the Actions secret. Keep 5 GiB free; preflight
  adds a conservative 2 GiB production allowance. Verified local media is retained.
- `pipeline.release_banked --channel <key> --max N` reuses normal YouTube publisher without
  model calls; downloads verify SHA-256. Long ID precedes children. Save prepared article
  after all YouTube IDs, then move folder to `Faceless Stockpile/released/`, never delete.
  Partial releases remain discoverable; existing uncertainty guards prohibit duplicates.
- `bank.yml`: hourly cron gated by JSON boolean `bank_mode_enabled` (default false) and
  inclusive ISO `bank_until`; manual dispatch intentionally bypasses those two gates.
  Global workflow concurrency + matrix max-parallel 3 runs all three explainer channels at once; Ten Tongues words banks run 3 at a time. Jobs spend most time rendering, not calling the model, so ~6 jobs keep the 4 LunaRoute lanes busy (extra requests queue at LunaRoute).
  Sync releases after normal sync only when `banked_release_per_day` > 0 (default 0),
  counting bundles per channel per UTC day, with existing quota reserves/calendar.
- Cross-runner settings locks fail closed after crashes. Owner may remove only
  `stockpile_lock_drive_upload` / `stockpile_lock_release_<key>` after verifying no live
  operation owns them. Setup, recovery, settings and exact commands: `docs/stockpile.md`.
  Dashboard Stockpile card is read-only and uses cached Drive quota; no Vercel Drive secret.

## Bank upload recovery (2026-11-13)
- `pipeline/drive.py` builds its client with a 300 s socket timeout (library default 60 s
  caused `TimeoutError` after a 502 on run 43221170818) and `next_chunk_retrying` resumes the
  same resumable session on transient errors (timeouts, connection/TLS/HTTP errors, 5xx/429),
  up to 10 attempts / 15 min per file. httplib2 must not treat 308 (Resume Incomplete) as a
  redirect (`plain_http`), or every upload fails with RedirectMissingLocation. Tests are mocked only.
- After exhausted article preparation, `bank_article_failed: true` is written to the long row's
  `qa_notes`; later bank/resume attempts skip the article instead of paying ~40 min again.
- Upload-only retry without re-producing: `gh workflow run bank.yml -f resume_id=<content-id>
  -f artifact_run_id=<failed-run-id>` restores `bank-<channel>-<run id>` and runs
  `python -m pipeline.stockpile --resume <id>`; details in `docs/stockpile.md`.

## Caption-aware QA (2026-11-12)
- All video QA callers supply narration as caption_text. Matching burned-in words are
  expected captions; only physically frame-cropped letters should be flagged as captions.
- Blocking caption/overlay findings downgrade to logged minor notes when narration is
  supplied, except cropping/cut-off, illegible/unreadable text, third-party watermarks/logos,
  nudity, gore, black frames and misleading claims. Strict QA still rejects minor findings.

## Bank article resilience (2026-11-12)
- Article evidence labels normalize casing, surrounding punctuation and known aliases to
  Fact / Important / Do You Know / Stat / Pro Tip; unknown labels still fail validation.
- Exhausted article preparation failures do not block banking passing media. Bundles store
  `article: null` in the manifest and `article_failed: true` in both the manifest
  and `qa_notes.stockpile`.
  Release publishes the videos and skips the missing article without model calls.

## Ten Tongues language channel (2026-11-13)
- Key `tentongues`, format `words`: one everyday word a day -> one long episode + ten Shorts (one per
  language) + eleven playlists (ten per-language "X word of the day" plus one for long episodes).
  Module `pipeline/words.py` (+ `words_tts.py`, `cards.py`), workflow `words.yml` (daily 03:30 UTC).
  Visuals are typographic cards (Pillow + raqm, Noto fonts), never stock footage. One model call
  per episode through the shared `Claude` interface (step `words`, schema built from the configured
  language list). Research, licences, owner setup and commands: `docs/language-channel.md`.
- Languages, TTS voices, colours and playlists live in `channels/tentongues/channel.json`. TTS:
  Kokoro language codes (needs `misaki[zh]`; Japanese needs fugashi/unidic-lite/pyopenjtalk-plus) and
  Piper ONNX voices (`piper-tts`, voices cached in `data/piper` / `PIPER_VOICES_DIR`). Only
  licence-verified voices. German (Piper `de_DE-thorsten-medium`, CC0) replaced Bengali on 2026-11-24
  (Bengali Shorts drew 0-5 views; German is a top "how to say X in" autocomplete language). Korean was
  considered and deferred: Piper `ko_KR-kss` is CC BY-NC-SA, and MeloTTS Korean loads `kykim/bert-kor-base`,
  whose README asks commercial users for an MOU. Arabic and Indonesian are deferred (unclear voice licences).
- Scheduler: `channel_calendar()` keeps the fixed calendar for the original three channels; other
  channels use `schedule` in channel.json. `shorts_same_day`, `shorts_spacing_hours` and
  `max_youtube_per_day` are per-channel; `rotate_shorts_order: true` (Ten Tongues, 2026-11-23) shifts the child Shorts' slot order by one each day so every language takes every hour in turn; the three-a-day cap still applies to the original channels.
  `playlists_for_shorts: true` lets Shorts join title-matched playlists (otherwise unchanged).
- Word inventory `channels/tentongues/words.json`; used markers in setting `words_used_tentongues`
  plus existing long-video topics. `--word` forces a word; `--resume <id>` re-renders a saved
  episode (`out/<id>/episode.json`, also in `content.qa_notes.words_episode`) without paying again.
- Owner: create the YouTube channel/Instagram/Facebook, run `scripts/youtube_auth.py ... tentongues`,
  set `*_TENTONGUES` Actions secrets and Vercel vars, enable `yt_playlists_enabled`.

## Growth loop (2026-11-16)
- `docs/growth-log.md` is the running measure/diagnose/change log; `scripts/growth_snapshot.py` reproduces the numbers (read-only).
- `pipeline/publish/captions.py` builds Short descriptions, Reels captions, hashtags (channel.json `hashtags`, `caption_question`) and tags deterministically. Child Shorts post Reels when YouTube makes them public (sync `follow_youtube_to_reels`), gated by setting `reels_follow_youtube` (default true), so Reels are spaced one per day instead of four per burst.
- Shorts scripts target 75-110 words (daily Shorts 80-115, validation 70-160 for resumed saved responses). Do not raise them back without a retention reason in the growth log.
- `pipeline/publish/hub_share.py` posts every published hub article to its channel's Facebook Page (new ones at save time, older ones one per Page per day from sync); setting `fb_article_posts_enabled` (default true). Owner: invite friends to the Pages, add `pages_manage_metadata`, import the hub into Bing Webmaster Tools; request Google indexing for the remaining 16 articles over the next days.
- Round 2 (2026-11-17): explainer channels schedule child Shorts same-day (`shorts_same_day`, 4 h spacing, 3 uploads/day). `pipeline/publish/reschedule.py` (`scripts/compress_schedule.py --channel <key> [--apply]`) re-slots future non-public uploads under the current calendar and updates YouTube `publishAt`; sync runs `compress()` each cycle (settings `compress_schedule_enabled` default true, `compress_schedule_max_per_run` default 20 updates of 51 units) and stops on quota errors. Reels follow-up restores media, skips missing media, and only follows Shorts public in the last 7 days.
- Hook card (2026-11-17): portrait renders burn `hook_title` as a boxed headline for the first 2.5 s (`render(..., hook_text=)`, one drawtext per line: ffmpeg 8 draws newlines as missing glyphs). Prompts require subject-first hook titles (under 45 chars), keyword-first long titles and descriptions; ideation prefers named actor plus number. Research and rationale: growth log round 2b.
- Thumbnails (2026-11-19): `thumbnails.set` failures are errors; the image is kept in Storage `thumbs/<video id>.jpg` + setting `yt_thumbnail_pending_<video id>`, and sync retries per channel (`retry_pending_thumbnails`). Escape Velocity is unverified (`longUploadsStatus: eligible`) so its thumbnails fail until the owner verifies the phone. Design: 2-5 subject/number words, sharpest clean frame (`best_frame`), accent bar. CTR is Studio-only, not in any API.
- `tighten_shorts` (`pipeline/script.py`) rewrites any child Short over 110 words with one small `short_tighten` call (non-fatal, never on resumed scripts); word counts are logged per Short.

## Film recap tool (2026-11-16)
- Local: `pipeline/recap/*`, dashboard `/recap` (LOCAL_RECAP=1, loopback only). Cinematic recap format
  (hook, story, verdict) plus four Shorts with burned-in narration captions; voice am_fenrir.
- LunaRoute: GLM 5.3 thinks itself to `max_tokens` on long structured prompts. Recap sets
  `LUNAROUTE_THINKING_BUDGET=3000` for its own process (opt-in Messages `thinking` in `pipeline/common.py`)
  and uses small per-piece calls (beat sheet, three acts, one call per Short). Keep calls small.
- Cloud mode: `.github/workflows/recap.yml` + `pipeline/recap/cloud.py`: Drive `Faceless Recap/{inbox,review,
  approve,uploaded,done,failed}` in up to five accounts (`GDRIVE_RECAP_REFRESH_TOKEN_1..5`, full Drive scope via
  `scripts/youtube_auth.py url recapN`). Uploads only from `approve`. Rights sidecar required. Docs: `docs/recap.md`.
- Meta (2026-11-19): a Facebook account lock ("may have been hacked") deactivates every Page the profile manages and
  invalidates all Page tokens. Recovery: reactivate the Pages, regenerate one Explorer user token with all Pages opted in,
  run `scripts/meta_page_env.py --all` (hidden prompt, writes all `META_*_<KEY>` to .env), then owner re-sets the secrets.
  Page picture/cover/about need `pages_manage_metadata`, which the app token lacks; set them in the Page UI.

## Visual and sound pass (2026-11-24)
- Shorts carry an ordered `shots` list (2.5-4 s each): stock queries, or `CARD:` stat cards, `CHART: title | a=1, b=2`
  bar charts and `MAP: Country, Country | label` maps (`pipeline/graphics.py`, Natural Earth in assets/geo). Long-video
  shot lists may use the same prefixes. Escape Velocity queries name real spacecraft (NASA video, then NASA photos).
  No truncated fallback queries. Hook title 92 px black on the channel accent.
- `pipeline/sfx.py` synthesises cut whooshes and card hits (render `sfx_db`, default -17 dB; None disables).
- `pipeline/retention_review.py`: weekly from sync, stores drop-off moments in `retention_lessons_<channel>`;
  prompts include them via `retention_hint`. Details: docs/growth-log.md rounds 5 and 5b.


## Ten Tongues bank and film batch (2026-11-25)
- `python -m pipeline.words --channel tentongues --bank` produces a full episode (long + language Shorts) and stores it
  through `stockpile.bank_bundle` (Drive manifest, checksums, status `banked`, no publications, no explainer article).
  Words are claimed under the `words_pick_<key>` lock and marked used at pick time, so parallel bank jobs never repeat.
  Cloud: `gh workflow run words.yml -f bank=true -f count=N -f provider=lunaroute` (matrix, 3 at a time, max 20 per run;
  `provider=lunaroute` also sets LUNAROUTE_THINKING_BUDGET=3000). Bank runs log `runs.workflow = words-bank`.
- Release: `release_banked` publishes words bundles like others and then writes the deterministic words article.
  Sync runs `release_banked --channel tentongues --fill-gap`: after 06:00 UTC (`words_fill_after_hour_utc`), if no long
  video is scheduled for today or later and no live `words` run is in flight, one banked episode takes the next free
  calendar slot. Setting `words_bank_fill_enabled` (default true) turns it off. It never adds a second episode to a covered day.
- Film batch: `gh workflow run recap.yml -f action=produce -f parallel=N -f provider=lunaroute` runs N jobs (4 at once,
  max 40), each claiming its own inbox film (`recap_claim_<film id>` setting; stale after 6 h) and never uploading.
  Films without a rights sidecar stay in the inbox as `needs rights`. Uploads still come only from `approve` via the
  scheduled run, and every upload takes a channel calendar slot.
- Setting `stockpile_delete_released` (true since 2026-11-25, owner decision) permanently deletes a bundle's Drive folder after release instead of moving it to `released/`; `banked_release_per_day` raised to 2.
- Home-server stockpile (2026-11-25): `pipeline/homelab_store.py` stores bundles on ammaadlab `/mnt/data/stockpile` (287 GB,
  20 GiB floor) over Tailscale + SSH, same interface as Drive; checkpoints record `backend`, so existing Drive bundles still
  release from Drive. Actions variable `STOCKPILE_BACKEND=homelab` switches new banking; bank/words/sync workflows then join
  the tailnet (secrets `TS_OAUTH_CLIENT_ID`, `TS_OAUTH_SECRET`, tag `tag:ci`) and use `HOMELAB_SSH_KEY` (key restricted to
  100.64.0.0/10 in the server's authorized_keys). Locally: `HOMELAB_SSH_KEY_FILE=~/.ssh/faceless_ci_stockpile`.

## Motion graphics and channel fonts (2026-11-25)
- Remotion project in `motion/` (pinned 4.0.547; `motion/node_modules` and `motion/out` are git-ignored) and `pipeline/remotion.py`. Segments are typed footage | chart | map | diagram | text | presenter (`render.apply_shots`); prefixes CARD/TEXT, CHART, MAP, TIMELINE/SCALE/ORBIT, PRESENTER. `presenter` is a stub (`render._presenter_slot`) where the owner's clone will plug in.
- channel.json `style.motion` (default false) turns Remotion on; on runners `remotion.ensure_installed()` runs `npm ci` and `npx remotion browser ensure` once. Failures fall back to the Pillow graphic. Ten Tongues uses the WordReveal composition for the native-word card.
- Fonts: channel.json `style.fonts.caption/headline` -> `assets/fonts/ofl/` (OFL), resolved by `render.font_for`; copied to `motion/public/fonts` at bundle time (git-ignored copies). Captions are an ASS file built from TTS word timings (`render.write_ass`): 2-3 words, white with black outline, the spoken word in the accent. libass `fontsdir` must be exactly the caption font's folder.
- Concat with `-c copy` needs identical timebase/pix_fmt: every slot passes `render._uniform` (yuv420p, 30 fps, 1/15360).
- Owner one-off `--now` (run_all and words): public immediately, no backlog brake, publish_at set to the upload time.

## Media off Supabase (2026-11-30)
- The Supabase free plan (1 GB storage / 5 GB egress) got the project restricted on 2026-11-29, so
  the pipeline no longer writes any video/image file to Supabase Storage. Database rows stay there;
  files live on the home-server store (`pipeline/homelab_store.py`, Tailscale + SSH, same backend the
  stockpile uses). `pipeline/article.py`'s hub thumbnail upload to the `media` bucket is the only
  Storage use left (tiny; public pages need it).
- `meta.publish_instagram_reel(video, caption)` takes a local file, puts it on the `ig-temp` GitHub release for a
  minute (`_temporary_media_url`), passes that `video_url`, then deletes it. Instagram Login rejects resumable uploads
  ("The parameter video_url is required", checked 2026-12-02). Every caller restores the file first (`_local_file`).
- Durable references are `homelab:<key>`: Short copies `media/<YYYYMMDD>/<file>` in `content.media_url`
  (`_media_ref`), queued YouTube files `youtube-queue/<content id>/<file>` in `publications.media_key` /
  `thumbnail_key`, pending thumbnails `thumbs/<video id>.jpg`. `meta.store_media` / `meta.fetch_media` /
  `meta.delete_media` wrap the store. Restore paths still accept legacy `https://` release-asset URLs;
  legacy plain `youtube-queue` bucket keys and Supabase `media` URLs count as missing media (callers fall
  back to artifacts/rebuild). If the homelab store is unreachable, uploads that need a file fail loudly;
  there is no Storage fallback. The 45 MB queue cap and release-asset checkpoint are gone.
- Every workflow that reads/writes those files (produce, shorts, sync, words, recap, retry; bank and
  engage unchanged) joins the tailnet and writes the SSH key exactly like bank.yml, gated on
  `vars.STOCKPILE_BACKEND == 'homelab'`, and sets `HOMELAB_SSH_KEY_FILE`.
- `media_prune` now deletes a Short's homelab copy (settings unchanged: `media_prune_enabled`,
  `media_keep_days`, `media_prune_max_per_run`) once its YouTube is public past the keep window and no
  Reels are still queued/pending, then clears `content.media_url`.

## Owner to-dos in Jarvis (2026-12-07)
- Things only the owner can do go to Jarvis as to-dos, never as prose in a report:
  `python scripts/owner_todo.py add --key <stable-key> --text "<one short sentence>" [--channel <key>] [--url https://...]`
  (helper `pipeline.publish.jarvis.todo`). Same key = same item (text updated, never duplicated, a done item stays done);
  `done --key` / `reopen --key` when this side sees it fixed or broken again; `list` shows what was sent from here
  (setting `owner_todos`); `seed` sends the known items. `--repeat daily|weekly` makes a chore that comes back
  after the owner's midnight (Karachi) / Monday once ticked off; seeded chores: pin a comment per channel and
  share a Reel to Story (daily), read Studio Reach (weekly). Always pass `--url` to the page he must act on.
- Jarvis lists open ones (oldest first, max 5) under every 30-minute update and 2-hour summary; the owner ticks them
  off with the Done button in the Jarvis Inbox or WhatsApp `done <n>`. A new one is pushed once in waking hours.

## Accounts page and integration health (2026-12-04)
- Dashboard `/accounts` (owner only; reviewers get 404, nav link hidden): per channel YouTube/Instagram/Facebook
  handles + links, live check results, and owner login notes (email, which login, phone, free text) saved in
  setting `account_directory` via `PUT /api/accounts`. Never passwords, codes or tokens.
- `pipeline/health.py` checks YouTube OAuth + channel title, Instagram token (+ days left from
  `ig_token_refreshed_<key>`), Facebook Page token + scopes incl. read_insights (debug_token), per-channel GitHub
  secrets (names only), Supabase reachability + one probe per migration (`MIGRATION_PROBES`; add one per new
  migration), Claude key + month spend vs budget, LunaRoute, last daily-shorts/sync/engage runs, home-server free
  space, Drive token. Writes setting `integration_health`; details are redacted, tokens never stored.
- `.github/workflows/health.yml` runs it every 6 h (and "Check now" on the page). It maps every expected secret
  explicitly; a new channel key needs its five secret lines added there. Locally: `python -m pipeline.health --print`.

## Comments engine (2026-12-04)
- `pipeline/engage.py` (engage.yml, 6 h) + `pipeline/sync.py` (fetch). All nine channels' secrets are mapped in
  engage.yml, sync.yml and comments.yml; a new channel key needs its five secret lines in ALL three.
- Threads: YouTube `commentThreads` part=snippet,replies (same 1 unit; `comments.list` only when a thread has >5
  replies), IG `replies{...}`, FB `comments{...}`. Reply rows are stored as `<root id>.<reply id>`; only threads we are
  in (root is ours, e.g. the Short link comment, or we already replied) are kept. We always answer under the root and
  stop after 3 of our replies in one thread. No migration needed.
- Drafts (owner 2026-12-04: human and short): usually one sentence under ~15 words, casual, no filler openers or em
  dashes, questions only now and then; `humanize()` enforces it in code (max 2 sentences). Setting reply_tone_notes
  updated to match. Hardship (layoff, illness, money, grief; model `hold` flag
  plus `HARDSHIP` regex backstop) stays a flagged draft for the owner. Islam Heritage (`auto_reply: false`) never
  auto-sends and its drafts get `ISLAM_RULES` (no rulings, sects, politics; "ask a qualified local scholar").
- Comebacks (owner 2026-12-05): hostile-but-harmless comments (dismissive, "AI garbage", "boring") get a savage
  joke roast of their words/actions (model `hostile` flag; row `flag_reason='roast'`, not flagged); the video is mentioned
  only if they mention it. We always keep the last word: roast threads ignore MAX_TURNS and the daily reply cap
  (loop guard `ROAST_THREAD_DAILY` = 10 per thread per UTC day, the rest waits for tomorrow); a friendly thread past 3
  turns is answered only if they turn hostile. Guards in `engage.roast_ok`: never with threats/sexual/hate markers/spam
  (`NO_ROAST`) or hardship in the comment, never profanity or name-calling in the reply (Meta bullying rules), never on
  Islam Heritage (polite only). YouTube replies book 50 units in the quota ledger (keep 3000); when full they wait as
  reply_status `queued` and go out after the quota day resets, no model call.
- Translations (owner 2026-12-06): the same batched reply call returns `comment_en`/`reply_en`; stored (no migration)
  in setting `comment_translations` = {comments.id: {comment_en, reply_en}} (null when already English; newest 1000);
  the dashboard Inbox/Held shows them as "Translation:" lines. Owner-edited approved drafts keep the old reply_en.
  Backfill (free LunaRoute): `scripts/backfill_comment_translations.py [--dry-run]`.
- Owner approvals: dashboard Inbox > Held sets reply_status='approved' (+ edited draft_reply, flagged=false); engage
  posts every approved row under the thread root with its channel's account (no model call, no auto/daily gate,
  even with the budget guard closed), keeping 'approved' on failure until 3 attempts, then 'failed'.
- Topic ideas: `suggested_topic` -> lab/words channels append to setting `topic_suggestions_<key>`
  (list of {topic, comment_id, platform, comment, at, status:"new"}, last 50; the Short engine may read and mark them);
  long-video channels insert into `topic_queue` (added_by "comment", priority 5).
- Failed sends retry from the saved draft with no model call, max 3 attempts (setting `reply_attempts`). IG/FB reply
  errors now raise (they used to be marked sent). Facebook comments are liked (`auto_like`); YouTube hearts/pins and
  IG likes have no API.
- Fast check: `pipeline/comment_poll.py` (comments.yml, every 3 min since 2026-12-18, owner; futurework/tradewinds/
  filmreview stay on the 6-hourly sync). YouTube: one shared `videos.list` for all channels' videos of the last 7 days
  every run and the last 90 days every 30 min (1 unit per 50 videos); only videos whose comment count grew (setting
  `yt_comment_counts`) get their threads read, replies included. Safety net: each channel's newest threads + threads we
  replied to, every 2 h. About 2,500 units/day, booked in the quota ledger, skipped while < 3000 units remain.
  FB: one `/{page}/video_reels` call per Page per run (`fb_comment_counts_<key>`); after a refused login (code 190) that
  Page waits 2 h (`fb_login_refused_at_<key>`). IG: same, every run
  (`ig_comment_counts_<key>`, max 3 media read per run). Instagram comments arrive only since the owner published the
  Meta app on 2026-12-18 (before that the API returned empty lists). A comment the owner already answered in the app is
  stored as `skipped` (`sync.store_comments`).
  Triggered by the AWS scheduler as a LIGHT job (opslib.LIGHT_JOBS: dispatch only, no slot/retry/alert; the GitHub
  cron is the fallback but rarely fires on its own).
  Engage runs only for channels with new comments or approved replies. engage.yml shares concurrency group
  `comments` so the two never reply twice. A new channel key needs its secrets in comments.yml too.
- Question first-comments (owner 2026-12-04): `pipeline/publish/first_comment.py`. Child Shorts' link comment starts
  with a short question; standalone/lab Shorts get a question comment once public (comment poll, every 30 min, max 3
  per run, 50 units each, skipped under 3000 units left, setting `yt_question_comment_<video id>` marks it). Fixed
  per-channel QUESTIONS (no model); channel.json `first_comment_questions` overrides; setting
  `question_comments_enabled` (default true) turns it off. Roughly 15 Shorts/day -> ~750 units/day when quota allows.
  Read more (2026-12-06): when the Short's hub article exists the same comment ends with "Read more: <url>"; articles
  usually come later, so lab_articles calls `first_comment.add_read_more` (comments.update, 50 units; posts the combined
  comment if no question yet). Comment id saved in `yt_question_comment_<vid>`, marker `yt_read_more_comment_<vid>`.
- Facebook (owner 2026-12-05, reach plan): reply to EVERY viewer comment (skip only spam/scams/abuse), exempt from
  max_replies_per_day. Budget: ALL comment drafting stays within `engage_budget_usd` (0/month total; owner's 00 =
  0 Shorts + 0 comments); other platforms stop at `engage_other_budget_usd` (), Facebook may use the full 0.
  Hardship holds and Islam Heritage drafts-only still apply.
- Cost: model `claude-opus-5-5` on anthropic (funnier comebacks, owner 2026-12-05) (`LLM_MODEL_REPLY` overrides), one batched call per channel per run,
  hard cap setting `engage_budget_usd` (default 10) of month-to-date `engage` costs. Measured Oct-Dec 2026: $0.09 total.

## Daily Shorts system (2026-12-04, current production path)
The old pipeline (produce/shorts/words) is paused (setting `pipeline_paused`). Production is now:
- `.github/workflows/daily-shorts.yml` (main): crons 07:30 / 15:30 / 21:30 UTC, also dispatched by the
  homelab scheduler (jobs daily-shorts-am/pm/eve, slot guard). Matrix: tentongues (style chant) +
  escapevelocity, worldinnumbers, howitworksdrawn, hiddenpowers, whereitallbegan, islamheritage (style explain).
- Code for the styles lives on branch **shorts-test** (public; checked out into `lab-src/`): `lab/chant/`
  (one word, 5 of 10 languages per Short, rotation `lab/chant/lang_counts.json`, used words `used.json`;
  Arabic voice needs the CC BY credit line, added automatically; licences in `lab/chant/LANG_LICENCES.md`)
  and `lab/explain/` (topic -> facts with sources -> two fact checks (GLM flash + Sonnet) -> beats ->
  pre-render checks -> Remotion render -> automatic checks -> Opus judge >= 75, one automatic repair round;
  per-channel look/voice in `lab/explain/channels/<key>/`). Dev copy: worktree ~/Documents/faceless-shorts-lab
  (branch shorts-lab). Push lab code to shorts-test only after scanning for secrets/personal paths.
- A Short that fails checks/judge is a skipped slot (job stays green); only crashes are red. Nothing
  unchecked is ever posted. `scripts/publish_lab_short.py` posts YouTube public + IG/FB Reels
  (Reel retries twice); `--schedule ISO` = YouTube-only scheduled upload; `--review-first N` keeps a
  channel unlisted until setting `review_ok_<key>` is true (islamheritage: true since 2026-12-04).
- Budget (owner rule): setting `shorts_budget_usd` (default 90/month) split EVENLY per UTC day
  (`scripts/lab_budget.py`; ~0.33 USD per Short incl. repair, so ~8-9 Shorts/day). Every lab model call
  is logged to `costs` with step `lab_*`. Comments have their own ~10 USD/month; development spend is separate.
  Kill switch: setting `lab_paused` = true.
- HOLD MODE (owner 2026-12-11, Anthropic credit out until ~2026-12-14): repo variable `LAB_HOLD_MODE=true` (or setting
  `lab_hold_mode` true) routes every anthropic step to LunaRoute (`scripts/lab_hold.py` ROUTES: glm-5.3 text, muse-spark-open
  judge and Ten Tongues verify at 8000 tokens + 1 retry; thresholds unchanged), skips the USD budget share (daily caps stay),
  and NEVER posts: a passing Short becomes artifact `held-<channel>-<run id>` (14 days) + an entry in setting `lab_held`.
  Owner posts an approved one: `gh workflow run publish-held.yml -f run_id=<id> -f channel=<key>`. Off: `gh variable set LAB_HOLD_MODE --body false`.
- Viewer topic ideas: setting `topic_suggestions_<key>` (written by engage; statuses new/used/dismissed);
  the engines try 'new' ones first, still fully fact-checked.
- Outside watchdog: `.github/workflows/watchdog.yml` + `scripts/watchdog.py` daily 04:00 UTC: home server
  SSH port over Tailscale, posts in 24 h, channels that stopped for 48 h; failure = GitHub email + Jarvis alert.
- Homelab scheduler also re-enables workflows GitHub disabled for inactivity (daily keepalive).
- New channel keys/handles: worldinnumbers (@worldinnumbersexplained, IG worldinnumbers.daily), howitworksdrawn,
  hiddenpowers (@hiddenpowersdaily), whereitallbegan (@whereitallbegandaily), islamheritage (@islamheritagedaily,
  no Instagram yet). EV Instagram moved to escapevelocity.daily. Secrets copied by owner with
  `scripts/set_channel_secrets.sh <keys>`.
- islamheritage rules: strict sources, no hadith (v1), Quran only via api.alquran.cloud with reference,
  no rulings/sects/politics, never depict prophets/companions; comment replies never auto-sent.

- Old-style videos hidden (owner 2026-12-05, "hide, don't delete"): dashboard totals/charts/lists/Queue and the Jarvis API count only content ids containing `-lab-` (`dashboard/src/lib/old-style.ts`); setting `dashboard_show_old` (toggle on Analytics) brings the rest back. Monetization keeps YouTube's real totals.

## Monetization page (2026-12-04)
- Dashboard `/monetization` (owner only): per channel tabs, per platform cards with progress bars, green when met,
  and an ETA at the last 28 days' pace. Thresholds, Pakistan availability and official source URLs live in ONE file:
  `dashboard/src/lib/monetization-rules.ts` (`RULES_CHECKED`); update it when YouTube/Meta change rules.
  Checked 2026-12-04: open in Pakistan = YouTube YPP (1,000 subs + 4,000 long-video hours/12 mo or 10M Shorts
  views/90 d; from 1 Feb 2027 new applicants need 8,000 h or 20M) and Facebook Stars (500 followers for 30 days).
  Not in Pakistan: YouTube 500-sub fan-funding tier, Facebook Content Monetization/Subscriptions, Instagram Gifts/Subscriptions.
- Data: `pipeline/monetization.py` runs at the end of every full sync (not `--drain-only`) and writes setting
  `monetization_stats` ({updated_at, channels, history: 120 daily points}). YouTube channels.list (1 unit) +
  Analytics split by creatorContentType; IG `/me followers_count`; FB Page `followers_count`. A failed platform
  keeps its previous numbers with `error`. No migration. Manual: `python -m pipeline.monetization --print`.

## Blog for the daily Shorts (2026-12-06)
- `pipeline/lab_articles.py` (sync.yml step, every 6 h, `--limit 6`): one 800-1,100 word Plainsight article per
  public lab Short (ids with `-lab-`) that goes beyond the Short (background, how/why, numbers, what people get
  wrong, 3-5 FAQs, sources and further reading). FREE LunaRoute GLM only (forces `LLM_PROVIDER=lunaroute`,
  thinking off; never Claude). Facts may come only from SUPPLIED text: the Short's checked facts + fetched text of
  its source URLs + up to 2 English Wikipedia pages (Ten Tongues: the word's page + each language's page).
  Write -> one structural repair -> code drops sentences with numbers not in the supplied text, links, stock
  phrases and (Islam Heritage) rulings/sects/politics/hadith/unreferenced Quran -> a separate free-model check
  (`lab_article_check`) lists unsupported sentences, which are dropped -> saved only with >= 650 words left.
  First-version (300-500 word) articles are rewritten once, slug and date kept. ~4 min per article.
- Inputs: `content.qa_notes.lab.article_input`, saved by `scripts/publish_lab_short.py` at post time; fallback from
  the run's daily-* artifact (JSON entries via HTTP range requests, matched by title) or, for old Ten Tongues
  Shorts, the description. Settings: `lab_articles_enabled`, `lab_article_links_enabled` (both default true),
  `lab_article_attempts` (max 3 per Short; rewrite keys start `v2:`).
- Read-more links after saving: top line `Read more: <url>` of the YouTube description (51 units, marker
  `yt_article_link_<vid>`, retried each sync while quota is short); the YouTube question comment via
  `publish.first_comment.add_read_more` (comments session); Facebook Reel text (one attempt, marker
  `fb_article_link_<id>`). Instagram captions of lab Shorts end with "Full story: link in bio"
  (`cross_promotion.with_bio_link`); the bio link itself is set by the owner in the Instagram app.
  Each run also posts the newest unshared articles to the channel's Facebook Page as link posts, max
  `lab_fb_article_posts_per_day` (default 2) per Page per day, sharing hub_share's day counter.
- Hub: nine channels (daily Shorts channels first) with logos (`hub/public/channels/<key>.webp`), YouTube/Instagram/
  Facebook links (channel.json `facebook_url`), RSS and sitemap; vertical Short embed after the intro; "Read more"
  related cards; /contact, /editorial; /ads.txt only when Vercel env `ADSENSE_PUBLISHER_ID` is set. Owner AdSense
  and Search Console steps: `docs/adsense-checklist.md`.

## Instagram safety (2026-12-11)
5 of 7 new Instagram accounts were locked for automated activity (report: `out/instagram-bans/report.md` in the
main checkout). All guards live in `pipeline/publish/meta.py`; every Instagram Graph request goes through `meta._ig_call`.
- Kill switch `instagram_paused` (true or list of keys) still stops everything. `meta.ig_blocked()` = paused or locked.
- Lock circuit breaker: Graph code 190/9/368, subcodes 459/460/464/2207050/2207051, or checkpoint / "session has been
  invalidated" / "changed their password" / action-blocked text -> setting `ig_locked_<key>` = {at, reason}, Jarvis
  to-do `ig-locked-<key>`, and NO Instagram call for that channel (post, retry, poll, insights, replies, token refresh)
  until the owner deletes the setting (or sets it false) after clearing the check in the app.
- OWNER DECISION 2026-12-18: settings `ig_max_posts_per_day` = 100 and `ig_min_gap_hours` = 0 (no daily limit, all channels). The
  half-of-Meta's-quota check (~25 a day) and the lock breaker still apply. Back to safe mode: delete both settings.
- Post limits, checked inside `publish_instagram_reel` before anything is sent: `ig_max_posts_per_day` (default 1)
  and `ig_min_gap_hours` (default 4), counted from the channel's live instagram publications (published_at, else
  status_changed_at), then Graph `content_publishing_limit` (skip when usage reaches the daily cap or half of Meta's
  quota). Both settings accept a number or `{"<key>": n, "default": n}`. Over a limit raises `meta.IgSkip`: no failed
  row, no retry burned; the next sync posts it while the Short is under 48 h old.
- `follow_youtube_to_reels`: at most one Instagram Reel attempt per channel per run, newest first, only Shorts public in
  the last 48 h (`REELS_FOLLOW_IG_HOURS`). Facebook keeps the 7-day window.
- Retries (`pipeline/retry.py`, `scripts/publish_lab_short.py`): never while paused/locked or after a lock error;
  before posting, `meta.find_recent_reel` checks the account's recent media for a caption match and records that Reel
  instead of posting twice (unreadable media list = no post).
- INCIDENT 2026-12-19 01:00 PKT: all 10 Instagram accounts got a security checkpoint and all Facebook Page tokens were
  invalidated (190/460) within minutes, as on 2026-12-09. The day before had 18 Reels (usually 5-7), the first automatic
  replies (7) and 3-minute comment reads. Cause not proven.
  Recovery: owner runs `.venv/bin/python scripts/reconnect_meta.py` (Facebook once, then each Instagram account; updates .env,
  `ig_token_<key>`, Actions secrets and removes the locks; `--check` only shows which logins work). Owner 2026-12-19: no slow mode.
- OWNER DECISION 2026-12-18: setting `ig_reply_min_age_days` = 0 (new accounts auto-reply at once) and Instagram comments are
  checked every 3 min. The 10-replies-a-day cap and the lock breaker still apply. Back to safe mode: delete the setting.
- Comments: Instagram auto-replies only once the account is `ig_reply_min_age_days` (default 30) old, counted from
  `ig_account_started_<key>` (set to now on first sight), then at most `ig_max_replies_per_day` (default 10) per account;
  never a roast on Instagram. Drafts are still written; owner-approved replies are not capped.

## Three new channels: AI Shift Today, The Leo & Mia Show, Biscuit & Pepper (live 2026-12-14)
- Keys `aishift`, `leomia`, `pets` (YouTube only so far; handles and ids in docs/setup). One Short a day each:
  `.github/workflows/daily-new-channels.yml`, crons 12:10 / 16:10 / 20:10 UTC. The later slots are backups: the gate
  `lab_budget.py check --until-posted` skips a channel that already posted today (max 3 runs a day, same even daily
  USD share and `lab_paused` switch as the other lab Shorts). The homelab scheduler does not know this workflow yet.
- Engines run from branches **aishift-live** (`lab/aishift/live.py`) and **toon-live** (`lab/toon/daily.py`); develop on
  `claude/aishift-acting` and `claude/toon-pilot-1fbc1b`, then push to the live branch. The bot commits used topics and
  episodes to the live branches, so merge, never force-push.
- Writing is free LunaRoute; AI Shift's second fact check and every final judge (>= 75, no blocking item) are Claude. A try
  that fails is followed by another one (up to 4 per run). Cartoons first use `lab/toon/ready.json`, then write new ones.
- Test without posting: `gh workflow run daily-new-channels.yml -f channel=leomia -f dry_run=true`; post that result with
  `-f channel=leomia -f post_from=<run id>`. Cartoon sound kit: release `lab-kits`.
- channel.json `"articles": false` keeps a channel out of the blog (`pipeline/lab_articles.py`).

## Views sync (2026-12-15)
- `stats.yml` runs every 5 minutes (homelab light job; GitHub cron is the weak fallback): `pipeline.sync --stats-only`,
  posts from the last 3 days only. YouTube every run through ONE shared `videos.list` for all channels (1 unit per 50
  videos, ~290 units/day, not in the quota ledger); Facebook every 15 min, Instagram every 30 (`SOCIAL_EVERY_MIN`, last
  reads in setting `stats_social_last`). Keep Instagram at 30: accounts were locked before. Older posts: 6-hourly full sync.
- Watch time is read only by the full sync; light snapshots carry the last values over.
- `jarvis_stats` runs in the same job but reports once per half hour (`on_beat`). There is no cache warm-up any more
  (removed 2026-12-23): the job only tells the sites that data changed, see "Vercel CPU rules".
- Ops Desk (`ops_desk_stats`, anon key, 3 s limit) reads finished days from `views_daily` (migration 022) and counts later
  days live from `metrics`. The full sync adds finished days (`refresh_views_daily`); if it stops, answers stay right but
  slower. `sql-tests.yml` checks it against the old function on a throwaway Postgres.

## AWS server, live dashboard, database backup (2026-12-15)
- AWS Lightsail `faceless-ops` (ap-south-1, $12/mo from free credit; free plan ends 2027-03-07, data deleted 90 days later
  unless upgraded): public 13.200.148.57, Tailscale `faceless-aws` 100.90.201.126, ssh alias `faceless-aws` (user ubuntu,
  key ~/.ssh/faceless_aws). Runs the faceless-ops scheduler (`/home/ammaad/faceless-ops`, moved from the home server, which
  keeps a stopped copy as backup; never run both) and the media store `/mnt/data/stockpile` (user `ammaad`, CI key
  restricted to 100.64.0.0/10). Supabase stays the database (owner decision 2026-12-15).
- Nightly database backup: `scripts/db_backup.py` as systemd timer `faceless-db-backup` (02:00 UTC) on AWS, every table as
  gzip JSON lines in `/mnt/data/backups/db/<date>/` + manifest, 14 days kept. Keys in `/home/ammaad/faceless-backup/db.env`
  (mode 600). Health check reads the size through `rpc/db_size_bytes` (migration 023): amber at 80% of 500 MB, red at 95%.
- Live dashboard: migration 023 adds publications/content/runs to the `supabase_realtime` publication. `/api/live`
  (server-sent events, behind login) streams Realtime row changes (service key, server only) and running GitHub jobs
  (ETag polling every 15 s, job steps every 30 s, only while someone is watching; ETA = median of the last 15 successful
  runs). `LiveRuns` on the home page shows progress bars, toasts uploads/failures and refreshes the page data.
  This stream exists only on our own server: on Vercel `/api/live` answers 204 and `LiveRuns` loads the jobs once
  (`/api/live?once=1`) with a Refresh button ("Vercel CPU rules").
- Hosting (2026-12-23): both apps are moving back to Vercel Hobby, dashboard first, hub 3 days later (owner switches DNS;
  steps and rollback in `docs/vercel-return.md`). The AWS copies below stay running as the fallback for 7 days after each
  switch; the scheduler, media store and backups stay on AWS for good.
- Dashboard (port 3000) and hub (3001) run on AWS behind Caddy (auto HTTPS). Deploys are pull-based: timer
  `faceless-deploy` runs `scripts/aws_deploy.sh` (/usr/local/bin/faceless-deploy) every 5 min; a change under `dashboard/`
  (hub: `hub/` or `channels/`) on main rebuilds in /home/ammaad/src, copies to /home/ammaad/<app>, restarts. A failed build
  keeps the live version (/tmp/deploy-<app>.log). Settings: /home/ammaad/<app>.env (600). After editing the script in the
  repo, copy it to /usr/local/bin/faceless-deploy. Public ports: 80/443 only; SSH via Tailscale (key expiry off).

## Shorts stock on Google Drive (2026-12-15, branch claude/lab-stock, off until enabled)
- `scripts/lab_stock.py` keeps a reserve of finished, checked Shorts per channel on Drive (`pipeline/drive.py`,
  `GDRIVE_REFRESH_TOKEN`): `Faceless Stock/<channel>/<id>/` = final.mp4, data.json, result.json, sheet.jpg, manifest.json
  (sha256 of each file, uploaded last). Index per channel in setting `lab_stock_<key>` = {items, fills}; item status
  ready -> posting -> used | failed, or ready -> expired (past `fresh_until`, default 30 days).
- Fill: `stock-fill.yml` (03:00 UTC, a quiet hour: at 22:00 it overlapped the 21:30 round and LunaRoute returned 429) dispatches `daily-shorts.yml` / `daily-new-channels.yml` with `stock=true` for channels
  below `lab_stock_target` (default 3), at most `lab_stock_fill_max_per_day` (2) attempts per channel per day. Same engines,
  checks and judge; free writing with the Claude fact check + judge (lab_hold `--free` routes, costs logged as
  labfree_/lab_gate_). `lab_budget check --stock` runs first: the Claude gates are paid only from the month's unspent
  money (month spend + gates within the even pace to date minus the Ten Tongues reserve), then `lab_stock need` books the attempt. A passing Short is banked and its topic marked used; fill runs never post.
- Use: `stock-post.yml` (23:05 UTC, only after `lab_stock_post_after_hour_utc` = 22) posts the oldest ready item of a
  channel that posted nothing today, skipping topics posted on the channel in the last 14 days, via `publish_lab_short.py`.
  Failed posts are marked failed, never retried automatically (`lab_stock.py mark --status ready` to retry).
- Both stop while `lab_paused` or hold mode is on; the crons do nothing until setting `lab_stock_enabled` is true.
  `python scripts/lab_stock.py status` prints one line for all channels; `list`, `expire --prune` (deletes used/expired folders).

## Search-trend topic feed (live 2026-12-16, owner go)
- `scripts/lab_trends.py` + `trends.yml` (02:30 UTC): YouTube/Google autocomplete phrases that fit each channel, filtered by one
  free LunaRoute call, up to `lab_trends_per_day` (3) per channel into `topic_suggestions_<key>` with platform "trends".
  Setting `lab_trends_enabled` = true since 2026-12-16. Engines (shorts-test `lab/kit/suggest.py`) offer viewer ideas first,
  then trend ideas; all still pass fact checks and the judge. AI Shift and cartoons don't read the box yet. Research:
  `docs/keyword-research.md`. Captions: IG/FB at most 3 topic hashtags, YouTube `#shorts` + 2.

## Stretch keywords (live 2026-12-16, owner go)
- `pipeline/publish/stretch.py`, called by `scripts/publish_lab_short.py` when setting `stretch_keywords_enabled` is true:
  the searched phrase for the Short's topic plus up to 3 bigger searches it really answers (fridge -> heat pump). Each phrase
  must come back from YouTube autocomplete AND get a quoted answer from the Short (free LunaRoute check, no outside
  numbers); Ten Tongues phrases must be "say <word>". Output: YouTube tags + description top line, Instagram caption opener
  (`content.qa_notes.lab.stretch.ig_line`, read by `captions.reels_caption`), Facebook question. Any failure = normal
  captions. Samples without posting: `gh workflow run trends.yml -f stretch_sample=5`.

## Weekly strategist (2026-12-17, branch claude/strategist, off until enabled)
- `scripts/lab_strategy.py` + `strategy.yml` (Mondays 01:00 UTC; dispatch with `channel`, `dry_run`): for all ten
  Shorts channels, views per lab Short from the latest `metrics` snapshot grouped into topic families (regexes in
  `FAMILIES`, one free LunaRoute call for leftovers, remembered in `strategy_<key>.post_families`); family median vs
  channel median over 28 days (posts >= 2 days old) gives weight = 1 + (ratio-1)*n/(n+2) in 0.5..2 (winners n>=2,
  ratio>=1.5; losers n>=3, ratio<=0.5); demand from `lab_trends.gather`/`gather_words`; competitors via YouTube
  search.list + videos.list (101 units, max `strategy_search_calls_per_week` = 10 per run, quota ledger with 3,000
  kept, never on dry runs); a season calendar (sky events, holidays, tabular Hijri dates). One free LunaRoute call
  per channel (never Claude) proposes topics with the channel's rules (shorts-test beliefs.md, toon series tone).
  Code drops rule breakers (Islam Heritage: rulings, sects, politics, end-times, "science in the Quran",
  depictions), loser families, duplicates and topics without an existing Wikipedia page (Wiktionary for Ten Tongues).
- Best `strategy_per_week` (5) go to `topic_suggestions_<key>` as platform "strategy" (extra keys family, score,
  base). Open strategy items are re-scored weekly and kept at the end of the list, best last (engines offer the last
  first); unused ones go after 21 days. Strategy/trend items of loser families and viewer ideas that break the rules
  are set to status "dismissed". lab_trends.prune trims bot items (trends, strategy) before viewer ideas.
- Writes `strategy_<key>` = {updated_at, winners, losers, family_stats, season, queued, dismissed, rejected, notes,
  ...}, artifact `strategy-<run id>` (report.md + results.json) and one Jarvis report per week.
- Gates: `lab_strategy_enabled` (default false), `lab_paused`. Dry run: reads only (no settings, quota, cost rows or Jarvis).
  AI Shift and the cartoons do not read the suggestion box yet, so their queued ideas wait for the engines.

## Comment -> DM (2026-12-23, owner)
- `pipeline/publish/comment_dm.py`, run by the 3-minute comment poll: on channels whose channel.json has `comment_dm`
  (AI Shift: any comment), a viewer comment on an Instagram Reel gets ONE private reply (Instagram Private Replies,
  `POST /{ig-user-id}/messages` with `recipient.comment_id`, within 7 days) carrying the Short's hub article link.
  It waits until lab_articles has saved the article. One DM per person per Short; `comment_dm_max_per_day` (default 50
  per account), kill switch `comment_dm_paused` (true or list of keys). State in setting `comment_dm_<key>`;
  a permission refusal is saved in `comment_dm_error_<key>`. Goes through `meta._ig_call` (pause/lock breaker apply).
- The Instagram caption of those channels ends with the channel's `comment_dm.cta` instead of "link in bio".
- AI Shift now has blog articles (its `articles: false` was removed) and is listed on the hub.

## Alternating formats (2026-12-23, owner: one format per day, alternating; race type changes monthly)
- Cartoons (toon-live `lab/puzzle/race.py`, `daily.py`; ready.json "puzzle+race"): leomia and pets alternate puzzle
  and race days (leomia one day offset). Race type by month: life (Dec), out, duel, stack. Up to 4 recent commenters'
  usernames become fan name tags ("your comment adds a player"); race scripts start with "RACE:" (no next-day answer)
  and their first comment asks viewers to comment their name (`first_comment.RACE_QUESTIONS`).
- AI Shift (aishift-live `lab/aishift/live.py`): news and an English two-character how-to explainer alternate by date
  (topics in `lab/aishift/howto.json`, one official help page each, same fact checks; explainer days fall back to news
  on the last try).

## Vercel CPU rules (2026-12-23, owner; read before touching dashboard/, hub/ or any scheduled job)
Vercel Hobby paused the whole account on 2026-12-12: Fluid Active CPU 4 h 4 m of 4 h. Cause: `stats.yml` and `sync.yml`
called `/api/warm`, which rendered 23+ dashboard pages per call, and `refreshData()` started a second round. Both apps
then ran on AWS until the move back (steps and rollback: `docs/vercel-return.md`).
- **Budget:** 4 h per 30 days = 8 CPU minutes a day for ALL the owner's Vercel projects together. Dashboard under 2 a day,
  hub under 2 a day. Measured 2026-12-23 (local production build): dashboard about 40 s a day at 50 views (worst case
  about 75 s), hub about 20-35 s a day at 500 views + 1,000 crawler hits. A cached hub page costs nothing (CDN).
- **No warm-up jobs.** Nothing renders pages ahead of a visit. `/api/warm` is gone; do not bring it back in any form.
- **No scheduled rendering.** No workflow, ops job, pipeline step, script, cron or uptime monitor may request a page or
  API route of either site. The only allowed scheduled call is the token-protected `POST /api/revalidate`
  (`pipeline/site_cache.py`, env/secret `CACHE_TOKEN`), which marks cached data stale and renders nothing:
  dashboard after a full sync, and from the 5-minute stats job only when a number changed and at most once an hour
  (`{"scope":"metrics"}` unless a post changed state); hub once per batch of articles that were published, edited or
  whose future `published_at` just passed (`flush_hub`, also run by the stats job, so scheduled articles appear on time).
  `tests/test_no_scheduled_site_calls.py` fails on any other call; `tests/test_vercel_cpu_rules.py` guards the rest.
- **No long streams.** `/api/live` answers 204 on Vercel (`process.env.VERCEL`); `LiveRuns` loads jobs once
  (`/api/live?once=1`) and has a Refresh button. The stream, Realtime subscription and timers exist only on our own server.
- **No polling under 60 seconds**, and none in a hidden tab: client polling goes through `usePoll` (`dashboard/src/lib/poll.ts`).
  No `router.refresh()` on a timer or on database events.
- **No revalidate under 1 hour.** Hub timers are only a safety net because the pipeline's call refreshes at once: lists
  (home, channel pages, feeds, sitemap) 6 h, article pages 7 days, share images 30 days. Hub pages must stay static/ISR:
  no `searchParams`, `cookies()`, `headers()` or middleware (paging is `/c/<channel>/page/<n>`). Never put "now" inside a
  cached query (it makes every read unique); filter by time when rendering (`hub/src/lib/articles.ts`). A page lives
  only as long as the shortest-lived cache it reads, so helpers used by pages cache for a week or more (check the
  `s-maxage` header of a built page after any change). Article pages read
  only the tag `article:<slug>`; do not tag the "related" archive, or every publish rebuilds every article.
- **Dashboard links** use `prefetch={false}` (every page there is dynamic; a prefetch renders a page nobody opened).
- **Jarvis** reads `/api/jarvis/summary` once each morning and `/api/jarvis/query` for weekly/monthly reports and as a
  fallback when the pushed stats are stale. On Vercel each exact question is answered from cache for 30 minutes
  (`dashboard/src/lib/jarvis-cache.ts`). Do not add Jarvis reads; push numbers from the pipeline instead (`pipeline/jarvis_stats.py`).
- **Tracker:** `hub/public/t.js` sends one pageview, clicks, one leave summary and at most one heartbeat a minute.
- **Deploys:** `vercel.json` builds production only and skips unchanged folders. A hub deploy empties its page cache
  (every page rebuilds once, ~0.4 s each with its image), so batch hub changes instead of pushing many small ones.
- **Any new scheduled call, stream, poller or shorter cache time needs a CPU estimate (calls per day x measured ms) and
  the owner's OK first.** Measure with a local production build (`VERCEL=1 next start`) and the server process's CPU time.
- If Vercel > Usage > Fluid Active CPU passes 8 minutes a day, point DNS back to AWS first (`docs/vercel-return.md`), then look for the cause.

## Owner's own voice on the English explainer channels (2026-12-23, owner)
- Escape Velocity, Hidden Powers, How It Works Drawn, World in Numbers, Where It All Began and Islam Heritage narrate in
  the owner's cloned voice: the daily-shorts step "Owner's own voice" copies his 'cha' recording (`en/cha.mp3`, chosen
  from my-voice round 5, 15 s from 0.5 s) from the private store `voice-clone/ref/` and replaces the channel's designed
  Chatterbox reference on the runner only. Recordings never go into git or artifacts (public repo). These channels set
  `synthetic_media: false` (own-voice clone, exempt). Off: repo variable `OWNER_VOICE=false`. Hindi twins keep their own recordings (hindi-twin.yml).

## Hindi twin channels (2026-12-23, owner)
- Keys `hiddenpowershindi`, `howitworksdrawnhindi`, `worldinnumbershindi`, `escapevelocityhindi` (YouTube only; created
  2026-12-23 under the business Google account, OAuth tokens in `.env` as `YT_REFRESH_TOKEN_<KEY>`). Owner copies them to
  Actions secrets with `bash scripts/set_channel_secrets.sh <the four keys>`; until then the twin job skips with a warning.
- `.github/workflows/hindi-twin.yml` runs after every daily-shorts run: an English explain Short of the four channels that
  passed AND was posted (DB check) is translated (free LunaRoute, back-translation fact check, no digits or Latin words),
  voiced in Hindi by Chatterbox multilingual from one of the owner's own recordings (`lab/hindi/voices.json`, fetched from
  the private store, never committed or uploaded), rendered with the same pictures and Hindi captions, checked with the
  same automatic checks (no Kokoro fallback), then posted with `publish_lab_short.py`. `synthetic_media: false` (own-voice clone, exempt).
  Code: `lab/hindi/twin.py` (shorts-test). Off: repo variable `HINDI_TWIN=false`. Renders kept on the store under
  `voice-clone/twins/`. Test: `gh workflow run hindi-twin.yml -f source_run=<daily run id> -f channel=<en key> -f dry_run=true`.

## Faceless MCP server (2026-12-23, owner go)
- `mcp/` (TypeScript, `@modelcontextprotocol/sdk`, Streamable HTTP, stateless): read-only tools over Supabase for Jarvis
  and Claude clients at `https://ammaad.online/mcp/faceless` (Caddy on the AWS box -> 127.0.0.1:3005, systemd
  `faceless-mcp`, unit in `ops/aws/`, env `/home/ammaad/mcp.env`). Bearer token = the dashboard's `JARVIS_READ_TOKEN`
  value (env `MCP_TOKEN`), so Jarvis needs no new secret. 120 requests/minute per address.
- Tools: channels, summary, query, recent_uploads, post, runs, costs, held, todos, health, topics, comments. Settings are
  read only by exact allow-listed keys (the settings table also holds tokens; `mcp/test/server.test.ts` checks it).
  Viewer text comes back under `untrusted`.
- Jarvis numbers are the same code as the dashboard: `dashboard/src/lib/jarvis-loaders.ts` (queries, no Next imports) is
  used by `jarvis-data.ts` and bundled into `mcp/dist/server.mjs` with `jarvis-query.ts`, `jarvis-summary.ts`, `channels.ts`.
- Deploy: `scripts/aws_deploy.sh` rebuilds it when `mcp/` or `dashboard/src/lib` changes (`npm run build`, esbuild).
  Tests: `cd mcp && npm test`. Write tools come later and must go through Jarvis's approval gate, never straight here.
- The MCP server never touches Vercel: Jarvis reads it instead of the dashboard's `/api/jarvis/*` (kept as fallback).

## Knowledge search for Jarvis (RAG, 2026-12-23, owner go)
- Tool `search_knowledge` (faceless MCP server, Jarvis `faceless_search_knowledge`): plain-words search over AGENTS.md,
  docs/**/*.md, persona/*.md, channels/<key>/{beliefs,style}.md, the weekly strategist reports (`strategy_<key>`),
  retention lessons (`retention_lessons_<key>`) and one line per daily Short (title, date, status, views to 2 figures).
  Each hit names its source file or setting. Code: `mcp/src/knowledge.ts`.
- Storage: table `knowledge_chunks` + function `search_knowledge()` (migration 024, pgvector 0.8 in schema `extensions`,
  service role only). Hybrid ranking: vector distance and Postgres full-text, merged by reciprocal rank fusion.
  Row id = source + content hash, so only changed pieces are re-embedded. Pieces that look like credentials are dropped.
- Embeddings: free local model `Xenova/bge-small-en-v1.5` (384 numbers, q8 ONNX via `@huggingface/transformers`,
  ~34 MB, CPU). Never a paid API. The same code embeds documents (indexer) and questions (MCP server).
- Indexer `mcp/src/index-knowledge.ts` runs in `knowledge.yml` on pushes that change notes and daily 02:40 UTC
  (07:40 PKT); `--dry-run` counts only. It never calls the dashboard or hub. Model cached in Actions.
- On AWS the model sits in `/home/ammaad/.cache/faceless-models` (created once; unit has `ReadWritePaths` for it and
  `MemoryMax=700M`; `KNOWLEDGE_WARM=1` loads it at start, about 150 MB). `@huggingface/transformers` stays outside the
  esbuild bundle (native onnxruntime), so the live `mcp/` folder keeps its node_modules.
- New note sources: add them to `repoFiles()` / `dbPieces()` and the workflow's `paths`.
