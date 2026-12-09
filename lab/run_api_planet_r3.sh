#!/usr/bin/env bash
# Finishes planet round 3 on the Claude API (pay per use, hard cap $4 of the owner's $15 lab budget).
cd "$(dirname "$0")/.." || exit 1
exec 9>/tmp/shorts-lab-build.lock; flock -n 9 || exit 0
eval "$(sed -n '/^RULES=/,/^luna()/p' lab/run_build.sh | sed '$d')"
K=$(grep -E '^ANTHROPIC_API_KEY=' ~/Documents/faceless-business/.env | cut -d= -f2- | tr -d "\"'"); mkdir -p ~/.claude-api-lab
env -u ANTHROPIC_AUTH_TOKEN -u ANTHROPIC_BASE_URL -u ANTHROPIC_MODEL -u CLAUDE_CODE_OAUTH_TOKEN CLAUDE_CONFIG_DIR=$HOME/.claude-api-lab ANTHROPIC_API_KEY="$K" timeout 5400 ~/.local/bin/claude -p "$RULES
You CAN see images with Read (use it, sparingly, on downscaled stills). You have a strict small budget: do not read lab/rnd or anything not listed here, do not explore.
The planet Short exists and works. Do exactly lab/judge/planet-r3-brief.md. Read only: that file, lab/s_planet.py, motion/src/lab/Planet.tsx, lab/kit/{build,check,camera}.py, motion/src/lab/kit/*. Build: .venv/bin/python lab/kit/build.py planet all. Look at stills of the hook, fast-forward, verdict and end; fix until all checks pass and it looks professional on a phone. Finally write lab/build/planet-r3-report.md: what changed, any check that fails." --model claude-opus-5-5 --max-budget-usd 4 --output-format json --permission-mode acceptEdits --tools "Read,Grep,Glob,Write,Edit,Bash" --allowedTools "Read,Grep,Glob,Edit(lab/**),Edit(motion/src/**),Bash(npx tsc:*),Bash(npx remotion:*),Bash(.venv/bin/python:*),Bash(ffmpeg:*),Bash(ffprobe:*),Bash(cd motion:*),Bash(ls:*),Bash(mkdir:*)" --disallowedTools "Bash(git:*),Bash(npm:*)" --strict-mcp-config </dev/null > lab/build/planet-api-r3.log 2>&1
git add lab/s_planet.py lab/kit lab/build lab/judge motion/src; git commit -qm "shorts lab: planet round 3 (Claude API)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
cp lab/out/planet/final.mp4 lab/out/planet/r3.mp4
