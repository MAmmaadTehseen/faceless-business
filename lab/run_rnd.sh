#!/usr/bin/env bash
# Resumable: one small Pro job per file; finished files are committed and skipped next time.
cd "$(dirname "$0")/.." || exit 1
exec 9>/tmp/shorts-lab-rnd.lock; flock -n 9 || exit 0
unset ANTHROPIC_API_KEY ANTHROPIC_AUTH_TOKEN ANTHROPIC_BASE_URL ANTHROPIC_MODEL CLAUDE_CODE_OAUTH_TOKEN
export CLAUDE_CONFIG_DIR="$HOME/.claude-pro"
for f in hooks voice covers seo animation ideas scripts rubric SUMMARY; do
  [ -f "lab/rnd/$f.done" ] && continue
  tries=0
  until [ -f "lab/rnd/$f.done" ]; do
    tries=$((tries+1)); [ $tries -gt 40 ] && { echo "gave up on $f"; exit 1; }
    echo "$(date -Is) $f try $tries"
    timeout 2400 ~/.local/bin/claude -p "$(cat lab/rnd/brief.txt)
NOW DO ONLY lab/rnd/$f.md. First read any finished files in lab/rnd/. If $f.md exists, continue it. Save early and often, not only at the end. When complete, make its last line exactly: COMPLETE" \
      --model claude-opus-5-5 --permission-mode acceptEdits --tools "Read,Grep,Glob,Write,Edit,WebSearch,WebFetch" \
      --allowedTools "Read,Grep,Glob,Write(lab/rnd/**),Edit(lab/rnd/**),WebSearch,WebFetch" --strict-mcp-config </dev/null > "lab/rnd/$f.log" 2>&1
    if [ "$(tail -n1 "lab/rnd/$f.md" 2>/dev/null | tr -d '[:space:]')" = COMPLETE ]; then touch "lab/rnd/$f.done"; fi
    git add lab/run_rnd.sh lab/rnd && git commit -q -m "shorts lab: research progress ($f)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
    [ -f "lab/rnd/$f.done" ] || sleep 900   # usage limit or network: wait, then carry on
  done
done
echo "$(date -Is) all research done"
