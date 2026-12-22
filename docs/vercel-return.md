# Moving the dashboard and hub back to Vercel (2026-12-23)

Branch `claude/vercel-return`. Rules and reasons: "Vercel CPU rules" in `AGENTS.md`.
Dashboard first; hub 3 days later if usage is fine. The scheduler, media store and backups stay on AWS.

**Status 2026-12-23 03:30 PKT:** sections 0-3 are done (account active, `CACHE_TOKEN` in GitHub, both Vercel projects and
both AWS env files, code on `main`, AWS redeployed, both Vercel production builds Ready, stats job green and the
dashboard got its first refresh call). Left for the owner: section 4 (dashboard DNS), then section 5 on day 3.
The `*.vercel.app` addresses ask for a Vercel login (deployment protection); open them in a browser signed in to Vercel.

## 0. Before anything
- Vercel > account > Usage: the account must be active (it was paused 2026-12-12; the 30-day window ends about 2027-01-11).
- Jarvis needs no change: it keeps using the same address and token.

## 1. One shared secret (names only; never paste values into chat or commits)
Create one random value (for example `openssl rand -hex 32`) and store the same value in four places:
1. GitHub: `gh secret set CACHE_TOKEN` (used by `stats.yml` and `sync.yml`).
2. Vercel > dashboard project > Settings > Environment Variables > Production: `CACHE_TOKEN`.
3. Vercel > hub project > same place: `CACHE_TOKEN`.
4. AWS fallback, so both copies behave the same: add `CACHE_TOKEN=...` to `/home/ammaad/dashboard.env` and
   `/home/ammaad/hub.env`, then `sudo systemctl restart faceless-dashboard faceless-hub`.

## 2. Environment variables in Vercel (Production)
Dashboard project (root directory `dashboard`): `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `DASHBOARD_PASSWORD`,
`DASHBOARD_SECRET`, `DASHBOARD_REVIEWER_PASSWORD`, `GITHUB_TOKEN`, `JARVIS_READ_TOKEN`, `CACHE_TOKEN`, and the reply keys
the AWS copy has (`YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN*`, `META_ACCESS_TOKEN*`, `META_PAGE_ID*`,
`META_IG_USER_ID*`, `IG_ACCESS_TOKEN*`, `IG_APP_ID`, `META_APP_ID`, `META_APP_SECRET`, `ANTHROPIC_API_KEY`, `CLAUDE_MODEL`).
Most were there before the pause: compare with `sudo cut -d= -f1 /home/ammaad/dashboard.env` on AWS and add what is missing.
Do not set `LOCAL_RECAP`.

Hub project (root directory `hub`, "include files outside the root directory" on): `SUPABASE_URL`,
`SUPABASE_SERVICE_KEY`, `HUB_HASH_SALT`, `CACHE_TOKEN`; optional `NEXT_PUBLIC_SITE_URL`, `GOOGLE_SITE_VERIFICATION`,
`ADSENSE_PUBLISHER_ID`, `HUB_CONTACT_EMAIL`. Use the same `HUB_HASH_SALT` as AWS so visitor counts continue.

GitHub Actions: only the new secret `CACHE_TOKEN`. Optional variables `DASHBOARD_URL` / `HUB_URL` are not needed.

## 3. Ship the code
1. Merge `claude/vercel-return` into `main`. AWS picks it up within 5 minutes (`faceless-deploy` timer); the sites keep
   working there. From now on nothing calls `/api/warm`.
2. Vercel builds both projects from `main` (production only). Open each project's `*.vercel.app` production address and check:
   dashboard login works, Home/Content/Analytics load, "Refresh" appears next to the runs line; hub home, one article,
   one channel page, `/c/tentongues/page/2`.
3. `gh workflow run stats.yml`, then in its log look for no error from the site cache step.

## 4. Switch the dashboard (day 0)
1. In the DNS panel lower the TTL of `faceless` to 300 a few hours before.
2. Vercel > dashboard project > Domains: add `faceless.ammaad.online` and read the record it asks for. Expected:
   `faceless  CNAME  e153f023069e389a.vercel-dns-017.com` (use what Vercel shows if it differs).
3. Replace `faceless  A  13.200.148.57` with that CNAME. Wait until Vercel shows the domain as valid (certificate issued).
4. Open https://faceless.ammaad.online, log in, leave Home open for a few minutes.
5. Checks: Vercel > Usage > Fluid Active CPU after 24 h and 72 h. Expected well under 2 minutes a day for the dashboard.
   Above 8 minutes a day in total: roll back (section 6) first, then look for the cause.

## 5. Switch the hub (day 3, only if the dashboard usage is fine)
Same steps with the hub project and `hub  CNAME  3f699361bf648dce.vercel-dns-017.com` (confirm in Vercel > Domains).
Then check: an article page, `https://hub.ammaad.online/sitemap.xml`, a share image (`/a/<slug>/opengraph-image`),
and the dashboard's Analytics > Hub tab the next day (page views and seconds still arriving).
Check Fluid Active CPU after 24 h and 72 h again.

## 6. Rollback (takes effect within the DNS TTL, about 5 minutes)
1. DNS: delete the CNAME, put back `faceless  A  13.200.148.57` (and/or `hub  A  13.200.148.57`).
2. Nothing else: the AWS copies (`faceless-dashboard`, `faceless-hub`, Caddy) keep running the same code from `main`,
   and the pipeline's cache calls follow the domain name.
3. If Vercel itself is the problem, Vercel > project > Settings > pause the project so it stops using CPU.

## 7. After 7 days on Vercel without trouble
Keep AWS as it is for the scheduler, media store and backups. The two app services can then be stopped:
`sudo systemctl disable --now faceless-dashboard faceless-hub` (and remove the two apps from `aws_deploy.sh` in a later change).
Until then do not stop them. Caddy cannot renew a certificate for a name that points to Vercel; its current
certificates stay valid for weeks, which covers the 7 days.
