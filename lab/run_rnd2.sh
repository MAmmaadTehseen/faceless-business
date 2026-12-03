#!/usr/bin/env bash
# Waits for run_rnd.sh. If Pro reports a limit (or stops early), finishes the remaining parts on LunaRoute.
cd "$(dirname "$0")/.." || exit 1
left(){ for f in hooks voice covers seo animation ideas scripts rubric SUMMARY; do [ -f lab/rnd/$f.done ] || echo $f; done; }
while [ -n "$(left)" ] && systemctl --user is-active -q shorts-lab-rnd2; do
  grep -qiE "usage limit|limit reached|hit your .*limit|usage credits" lab/rnd/$(left | head -1).log 2>/dev/null && { systemctl --user stop shorts-lab-rnd2; break; }
  sleep 60
done
K=$(grep -E '^LUNAROUTE_API_KEY=' ~/Documents/faceless-business/.env | cut -d= -f2- | tr -d '"')
for f in $(left); do for try in 1 2 3 4 5 6; do
  echo "$(date -Is) $f on LunaRoute try $try"
  env -u ANTHROPIC_AUTH_TOKEN -u CLAUDE_CODE_OAUTH_TOKEN CLAUDE_CONFIG_DIR=$HOME/.claude-luna ANTHROPIC_BASE_URL=https://gw.lunaroute.com ANTHROPIC_API_KEY="$K" ANTHROPIC_MODEL=glm-5.3 ANTHROPIC_DEFAULT_HAIKU_MODEL=glm-5.3-flash MAX_THINKING_TOKENS=6000 \
  timeout 2400 ~/.local/bin/claude -p "$(cat lab/rnd/brief.txt)
NOW DO ONLY lab/rnd/$f.md. Read finished files in lab/rnd/ first. Continue $f.md if it exists. Save often. When complete its last line must be exactly: COMPLETE" --permission-mode acceptEdits --tools "Read,Grep,Glob,Write,Edit" --allowedTools "Read,Grep,Glob,Edit(lab/rnd/**)" --strict-mcp-config </dev/null > lab/rnd/$f.log 2>&1
  if [ "$(tail -n1 lab/rnd/$f.md 2>/dev/null | tr -d '[:space:]')" = COMPLETE ]; then touch lab/rnd/$f.done; fi
  git add lab/rnd; git commit -q -m "shorts lab: research progress ($f, LunaRoute)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
  [ -f lab/rnd/$f.done ] && break; sleep 120
done; done
