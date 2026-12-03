#!/usr/bin/env bash
# Pro (Opus) builds one round of the planet Short. Usage: run_pro_planet.sh <round>. Resumes the same session after limits.
cd "$(dirname "$0")/.." || exit 1
exec 9>/tmp/shorts-lab-build.lock; flock -n 9 || exit 0
R=$1; SID=lab/build/planet-session; eval "$(sed -n '/^RULES=/,/^luna()/p' lab/run_build.sh | sed '$d')"
[ -f $SID ] || cat /proc/sys/kernel/random/uuid > $SID
if [ $R = 1 ]; then TASK="Build the Short 'planet' (S1 in lab/rnd/scripts.md) to lab/judge/kit-art.md and lab/build/refs-plan.md. Reuse, fix or throw away the existing kit in motion/src/lab and lab/*.py (a weaker model made it); leave a clean reusable kit for four more Shorts. Real moving animation, never text slides. Compute every fact (lab/facts_planet.py -> lab/out/planet/facts.json and lab/build/planet-facts.md). Outputs in lab/out/planet/: final.mp4 (1080x1920, 30 fps, Kokoro voice, synthesised effects, -14 LUFS), sheet.jpg, hook.jpg, frame0.png, cover.png, script.txt, meta.json (3 hooks, title, description, hashtags). Self-critique against lab/rnd/rubric.md and fix at least twice before finishing. A separate judge (not you) will judge it."
else TASK="The independent judge reviewed the planet Short: read lab/judge/planet-r$((R-1)).md and fix every point, re-render lab/out/planet/final.mp4 and all side files, then verify with frames."; fi
for t in $(seq 1 30); do
  echo "$(date -Is) planet round $R try $t (Pro)"
  if [ -f lab/build/planet-started ]; then A="--resume $(cat $SID)"; else A="--session-id $(cat $SID)"; touch lab/build/planet-started; fi
  env -u ANTHROPIC_AUTH_TOKEN -u ANTHROPIC_BASE_URL -u ANTHROPIC_MODEL -u CLAUDE_CODE_OAUTH_TOKEN -u ANTHROPIC_API_KEY CLAUDE_CONFIG_DIR=$HOME/.claude-pro timeout 7200 ~/.local/bin/claude $A -p "$RULES
You are Opus and CAN see images with Read: use Read, not lab/look.py.
$TASK
If you were interrupted, continue from the files. When everything is finished create lab/build/planet-r$R.built containing OK." --model claude-opus-5-5 --permission-mode acceptEdits --tools "Read,Grep,Glob,Write,Edit,Bash" --allowedTools "Read,Grep,Glob,Edit(lab/**),Edit(motion/src/**),Bash(npx tsc:*),Bash(npx remotion:*),Bash(.venv/bin/python:*),Bash(ffmpeg:*),Bash(ffprobe:*),Bash(cd motion:*),Bash(ls:*),Bash(mkdir:*)" --disallowedTools "Bash(git:*),Bash(npm:*)" --strict-mcp-config </dev/null > lab/build/planet-pro-r$R.log 2>&1
  git add lab motion/src; git commit -qm "shorts lab: planet round $R (Pro)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
  [ -f lab/build/planet-r$R.built ] && ffprobe -v error lab/out/planet/final.mp4 && { cp lab/out/planet/final.mp4 lab/out/planet/r$R.mp4; echo BUILT; exit 0; }
  grep -qi "no conversation found" lab/build/planet-pro-r$R.log && { rm -f lab/build/planet-started; cat /proc/sys/kernel/random/uuid > $SID; }
  sleep 600
done
