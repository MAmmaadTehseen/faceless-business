#!/usr/bin/env bash
# Owner/agent helper: N AI Shift Daily samples in a row. Keys are read from the main checkout's .env into this
# process only (never printed). Usage: lab/aishift/run_samples.sh <id-prefix> [N] [extra daily.py args]
cd "$(dirname "$0")/../.." || exit 1
ENVF="${FACELESS_ENV:-$HOME/Documents/faceless-business/.env}"
k() { grep -E "^$1=" "$ENVF" | head -1 | cut -d= -f2- | tr -d "\"'"; }
export ANTHROPIC_API_KEY="$(k ANTHROPIC_API_KEY)" LUNAROUTE_API_KEY="$(k LUNAROUTE_API_KEY)"
B="$(k LUNAROUTE_BASE_URL)"; [ -n "$B" ] && export LUNAROUTE_BASE_URL="$B"
unset ANTHROPIC_AUTH_TOKEN ANTHROPIC_BASE_URL
P="$1"; N="${2:-1}"; shift 2 || shift $#
for i in $(seq 1 "$N"); do
  .venv/bin/python lab/aishift/daily.py --id "$P-$i" --max-usd 0.60 "$@" > "lab/out/$P-$i.log" 2>&1
  echo "$P-$i exit $?"
done
