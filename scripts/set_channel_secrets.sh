#!/usr/bin/env bash
# Owner-run: copy per-channel tokens from .env into GitHub Actions secrets. Values are never printed.
#   bash scripts/set_channel_secrets.sh worldinnumbers howitworksdrawn hiddenpowers whereitallbegan islamheritage escapevelocity
set -euo pipefail
cd "$(dirname "$0")/.."
[ $# -gt 0 ] || { echo "usage: $0 <channel key>..."; exit 2; }
for key in "$@"; do
  K=$(echo "$key" | tr a-z A-Z)
  for base in YT_REFRESH_TOKEN META_ACCESS_TOKEN META_PAGE_ID META_IG_USER_ID IG_ACCESS_TOKEN; do
    name="${base}_${K}"
    val=$(grep -m1 "^${name}=" .env | cut -d= -f2- | sed -e 's/^"//' -e 's/"$//' || true)
    if [ -z "$val" ]; then echo "skip   $name (not in .env)"; continue; fi
    printf '%s' "$val" | gh secret set "$name" >/dev/null && echo "set    $name"
  done
done
