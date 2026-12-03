#!/usr/bin/env bash
# Finishes planet round 2 on the Claude API (pay per use, hard cap $6 of the owner's $15 lab budget).
cd "$(dirname "$0")/.." || exit 1
exec 9>/tmp/shorts-lab-build.lock; flock -n 9 || exit 0
eval "$(sed -n '/^RULES=/,/^luna()/p' lab/run_build.sh | sed '$d')"
K=$(grep -E '^ANTHROPIC_API_KEY=' ~/Documents/faceless-business/.env | cut -d= -f2- | tr -d "\"'"); mkdir -p ~/.claude-api-lab
env -u ANTHROPIC_AUTH_TOKEN -u ANTHROPIC_BASE_URL -u ANTHROPIC_MODEL -u CLAUDE_CODE_OAUTH_TOKEN CLAUDE_CONFIG_DIR=$HOME/.claude-api-lab ANTHROPIC_API_KEY="$K" timeout 5400 ~/.local/bin/claude -p "$RULES
You CAN see images with Read (use it, sparingly, on downscaled stills). You have a strict small budget: do not read lab/rnd or anything not listed here, do not explore.
Another engineer was cut off mid-round. Done and good: lab/s_planet.py (new layout, props, schedule) and lab/kit/audio.py. NOT done: motion/src/lab/Planet.tsx still uses the OLD props. Read only: lab/judge/planet-r1.md (fix list), lab/judge/owner-voice-feedback.md, lab/s_planet.py, lab/kit/{audio,build,check,camera}.py, motion/src/lab/Planet.tsx, motion/src/lab/kit/*.
1. Voice: VOICE='am_michael'. Split paragraphs per sentence with own speed and lead pauses as in owner-voice-feedback.md; add short reactive lines ('But wait.'); keep 27-31 s; keep the numbers; adjust the pause and wpm checks for planned pauses; bump the voice cache version. All schedule word lookups and asserts must still hold.
2. Rewrite Planet.tsx to the new props: bars block (label AVERAGE DISTANCE FROM EARTH, VENUS and MERCURY bars with live averages at the end, becoming the verdict), big orrery with detailed planets (Mercury craters, Venus cloud bands, Earth), name labels from props.labels, whirl streaks in the fast-forward, orbits keep spinning through the verdict, strong winner moment, small model note, seam back to frame 0. Captions: 14+ px clear gap round the yellow box; use props.cap position and size.
3. Build: .venv/bin/python lab/kit/build.py planet all. Look at stills, fix, until all checks pass and it looks professional on a phone. Then write lab/build/planet-r2.built containing OK." --model claude-opus-5-5 --max-budget-usd 6 --output-format json --permission-mode acceptEdits --tools "Read,Grep,Glob,Write,Edit,Bash" --allowedTools "Read,Grep,Glob,Edit(lab/**),Edit(motion/src/**),Bash(npx tsc:*),Bash(npx remotion:*),Bash(.venv/bin/python:*),Bash(ffmpeg:*),Bash(ffprobe:*),Bash(cd motion:*),Bash(ls:*),Bash(mkdir:*)" --disallowedTools "Bash(git:*),Bash(npm:*)" --strict-mcp-config </dev/null > lab/build/planet-api-r2.log 2>&1
git add lab motion/src; git commit -qm "shorts lab: planet round 2 (Claude API)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
cp lab/out/planet/final.mp4 lab/out/planet/r2.mp4
