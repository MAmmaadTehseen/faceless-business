#!/usr/bin/env bash
# Builds the chant scene on the Claude API (pay per use, hard cap $4 of the owner's $15 lab budget).
cd "$(dirname "$0")/.." || exit 1
exec 9>/tmp/shorts-lab-build.lock; flock -n 9 || exit 0
eval "$(sed -n '/^RULES=/,/^luna()/p' lab/run_build.sh | sed '$d')"
K=$(grep -E '^ANTHROPIC_API_KEY=' ~/Documents/faceless-business/.env | cut -d= -f2- | tr -d "\"'"); mkdir -p ~/.claude-api-lab
env -u ANTHROPIC_AUTH_TOKEN -u ANTHROPIC_BASE_URL -u ANTHROPIC_MODEL -u CLAUDE_CODE_OAUTH_TOKEN CLAUDE_CONFIG_DIR=$HOME/.claude-api-lab ANTHROPIC_API_KEY="$K" timeout 5400 ~/.local/bin/claude -p "$RULES
You CAN see images with Read (use it, sparingly, on downscaled stills). You have a strict small budget: do not read lab/rnd or anything not listed here, do not explore.
Build exactly lab/build/chant-brief.md. Copy planet craft. Read only: that brief, lab/kit/*.py, lab/kit/README.md, motion/src/lab/kit/*, motion/src/Root.tsx, lab/s_planet.py (structure only), pipeline/words_tts.py, .github/workflows/words.yml. Render with .venv/bin/python lab/nb.py style PATH setup. Look at stills; fix until checks pass and it looks professional. Write lab/build/chant-report.md (what works, what fails, honest)." --model claude-opus-5-5 --max-budget-usd 4 --output-format json --permission-mode acceptEdits --tools "Read,Grep,Glob,Write,Edit,Bash" --allowedTools "Read,Grep,Glob,Edit(lab/**),Edit(motion/src/**),Edit(.github/workflows/lab-chant.yml),Bash(npx tsc:*),Bash(npx remotion:*),Bash(.venv/bin/python:*),Bash(ffmpeg:*),Bash(ffprobe:*),Bash(cd motion:*),Bash(ls:*),Bash(mkdir:*)" --disallowedTools "Bash(git:*),Bash(npm:*)" --strict-mcp-config </dev/null > lab/build/chant-api-r1.log 2>&1
git add lab/chant lab/kit lab/build motion/src .github/workflows/lab-chant.yml; git commit -qm "shorts lab: chant scene (Claude API)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
