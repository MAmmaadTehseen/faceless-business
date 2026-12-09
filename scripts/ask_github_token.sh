#!/usr/bin/env bash
# Hidden prompt: check a GitHub token, then save it to the dashboard's Vercel project.
set -uo pipefail
cd "$(dirname "$0")/../dashboard" || exit 1
read -rsp "Paste the GitHub token, then press Enter (nothing will show): " t; echo
t="${t//[[:space:]]/}"
[ -n "$t" ] || { echo "Empty. Nothing changed."; exit 1; }
runs=$(printf 'header = "Authorization: Bearer %s"\n' "$t" | curl -s -K - -o /dev/null -w '%{http_code}' \
  "https://api.github.com/user")
[ "$runs" = 200 ] || { echo "GitHub rejected this token (code $runs). Nothing changed."; exit 1; }
echo "GitHub accepted the token."
out=$(printf '%s' "$t" | vercel env add GITHUB_TOKEN production --force 2>&1)
if [ $? -ne 0 ] || grep -q '"status": "error"' <<<"$out"; then echo "Vercel save FAILED."; exit 1; fi
echo "Saved to Vercel. Redeploying the dashboard (about 1 minute)..."
u=$(vercel ls --prod 2>/dev/null | grep -m1 -oE 'https://[^ ]+')
vercel redeploy "$u" --target production >/dev/null 2>&1 && echo "Done: dashboard redeployed." || echo "Saved, but redeploy FAILED."
