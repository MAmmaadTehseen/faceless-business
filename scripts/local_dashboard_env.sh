#!/usr/bin/env bash
# Owner-run: make the local dashboard (http://localhost:3100) usable. Asks for your dashboard password
# (hidden), takes the Supabase keys from the repo .env, writes dashboard/.env.production.local (git-ignored),
# and restarts the local server. Nothing is printed.
set -euo pipefail
cd "$(dirname "$0")/.."
get() { grep -m1 "^$1=" .env | cut -d= -f2- | sed -e 's/^"//' -e 's/"$//'; }
read -rsp "Dashboard password (owner): " PW; echo
read -rsp "Reviewer password (Enter to reuse the owner one): " RPW; echo
F=dashboard/.env.production.local
umask 077
{
  echo "SUPABASE_URL=$(get SUPABASE_URL)"
  echo "SUPABASE_SERVICE_KEY=$(get SUPABASE_SERVICE_KEY)"
  echo "DASHBOARD_PASSWORD=$PW"
  echo "DASHBOARD_REVIEWER_PASSWORD=${RPW:-$PW}"
  echo "DASHBOARD_SECRET=$(openssl rand -hex 32)"
} > "$F"
systemctl --user restart dashboard-local && sleep 4
echo "Saved. Open http://localhost:3100 and log in."
