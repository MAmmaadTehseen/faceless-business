#!/usr/bin/env bash
# Pull-based deploy on the AWS server (systemd timer faceless-deploy, every 5 min, runs as root).
# For each app folder that changed on origin/main since its last deploy: build in the source
# checkout, copy into the live folder, restart its service. A failed build keeps the old version.
# Apps: "<folder>:<systemd service>:<paths that trigger a rebuild>:<build: next | npm>". Env files stay outside the
# copied folders. "npm" runs `npm run build` (the faceless MCP server bundles dashboard/src/lib, hence its watch list).
set -euo pipefail
SRC=/home/ammaad/src/faceless-business
APPS=("dashboard:faceless-dashboard:dashboard:next" "hub:faceless-hub:hub channels:next" "mcp:faceless-mcp:mcp dashboard/src/lib:npm")
STATE=/home/ammaad/.deploy
as() { sudo -u ammaad -H "$@"; }

mkdir -p "$STATE" && chown ammaad:ammaad "$STATE"
if [ ! -d "$SRC/.git" ]; then
  as git clone -q --filter=blob:none https://github.com/MAmmaadTehseen/faceless-business.git "$SRC"
fi
as git -C "$SRC" fetch -q origin main
as git -C "$SRC" reset -q --hard origin/main
HEAD=$(as git -C "$SRC" rev-parse HEAD)

for app in "${APPS[@]}"; do
  IFS=: read -r dir svc watch kind <<<"$app"
  [ -d "$SRC/$dir" ] || continue
  systemctl list-unit-files "$svc.service" >/dev/null 2>&1 && systemctl cat "$svc" >/dev/null 2>&1 || continue
  last=$(cat "$STATE/$dir" 2>/dev/null || true)
  if [ -n "$last" ] && [ -z "$(as git -C "$SRC" diff --name-only "$last" "$HEAD" -- $watch)" ]; then continue; fi
  echo "deploy $dir ${last:0:7} -> ${HEAD:0:7}"
  envf=/home/ammaad/$dir.env
  build="NEXT_TELEMETRY_DISABLED=1 npx next build"
  [ "$kind" = npm ] && build="npm run build"
  if ! as bash -c "cd '$SRC/$dir' && npm ci --no-audit --no-fund >/dev/null 2>&1 && set -a && . '$envf' && set +a && $build >/tmp/deploy-$dir.log 2>&1"; then
    echo "build failed for $dir; live version kept (see /tmp/deploy-$dir.log)"
    continue
  fi
  rsync -a --delete --exclude='.env*' "$SRC/$dir/" "/home/ammaad/$dir/"
  chown -R ammaad:ammaad "/home/ammaad/$dir"
  systemctl restart "$svc"
  echo "$HEAD" > "$STATE/$dir"
  echo "deployed $dir ${HEAD:0:7}"
done
