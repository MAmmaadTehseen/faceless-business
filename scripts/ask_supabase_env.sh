#!/usr/bin/env bash
# Prompts for the new Supabase project values (hidden input) and appends them to .env.
set -euo pipefail
ENV=.env
for name in NEW_SUPABASE_URL NEW_SUPABASE_SERVICE_KEY NEW_SUPABASE_ANON_KEY NEW_DB_PASSWORD OLD_DB_PASSWORD; do
  read -rsp "$name: " val; echo
  [ -n "$val" ] || { echo "empty, skipped $name"; continue; }
  sed -i "/^$name=/d" "$ENV"
  printf '%s=%s\n' "$name" "$val" >> "$ENV"
  echo "saved $name"
done
echo "done"
