#!/usr/bin/env bash
# Resumable sprint runner: builder = glm-5.3 (LunaRoute), judge = Opus 5.5 on Pro, falls back to LunaRoute.
cd "$(dirname "$0")/.." || exit 1
exec 9>/tmp/shorts-lab-build.lock; flock -n 9 || exit 0
K=$(grep -E '^LUNAROUTE_API_KEY=' ~/Documents/faceless-business/.env | cut -d= -f2- | tr -d '"')
RULES="You are in the faceless-shorts-lab worktree. Read lab/rnd/SUMMARY.md first, then only the sections you need of lab/rnd/animation.md, scripts.md, voice.md, covers.md, rubric.md. Reference frames are lab/refs/c*.jpg; they are ideas, never copy. 2D Remotion 4.0.547 only, project in motion/ (node_modules is a symlink: NEVER npm install). Python is .venv/bin/python (Kokoro, ffmpeg available). Put new TSX in motion/src/lab/, scripts in lab/, outputs in lab/out/<id>/. Do not touch pipeline/, channels/, .env, git, or anything outside this worktree. No publishing, no database. Simulations: seeded, precomputed, truthful. If you state a fact in a Short it must be computed here or sourced in lab/rnd. Always render real stills and LOOK at them before saying done: the Read tool CANNOT show you images, so use: .venv/bin/python lab/look.py \"specific question\" image.jpg [more.jpg] (a vision model answers; ask about overlap, cropping, readability, empty areas, what moves). Save often. ART DIRECTION (beats any conflicting lab/rnd layout): fill the 9:16 frame, the scene takes 55-65% of its height; empty background below the captions is a failure. Characters and objects are large, whole (never cut at the legs), detailed and flat-shaded with real environments (sky, ground, road, rain), not dots on dark boxes. No text overlaps anything. Counters are always whole or 1-decimal. Use lab/judge/kit-art.md when it exists."
luna(){ env -u ANTHROPIC_AUTH_TOKEN -u CLAUDE_CODE_OAUTH_TOKEN CLAUDE_CONFIG_DIR=$HOME/.claude-luna ANTHROPIC_BASE_URL=https://gw.lunaroute.com ANTHROPIC_API_KEY="$K" ANTHROPIC_MODEL=${2:-glm-5.3} ANTHROPIC_DEFAULT_HAIKU_MODEL=glm-5.3-flash MAX_THINKING_TOKENS=6000 timeout 3600 ~/.local/bin/claude -p "$RULES
$1" --permission-mode acceptEdits --tools "Read,Grep,Glob,Write,Edit,Bash" --allowedTools "Read,Grep,Glob,Edit(lab/**),Edit(motion/src/**),Bash(npx tsc:*),Bash(npx remotion:*),Bash(.venv/bin/python:*),Bash(ffmpeg:*),Bash(ffprobe:*),Bash(cd motion:*),Bash(ls:*),Bash(mkdir:*)" --disallowedTools "Bash(git:*),Bash(npm:*)" --strict-mcp-config </dev/null; }
pro(){ env -u ANTHROPIC_API_KEY -u ANTHROPIC_AUTH_TOKEN -u ANTHROPIC_BASE_URL -u ANTHROPIC_MODEL -u CLAUDE_CODE_OAUTH_TOKEN CLAUDE_CONFIG_DIR=$HOME/.claude-pro timeout 2400 ~/.local/bin/claude -p "$1" --model claude-opus-5-5 --permission-mode acceptEdits --tools "Read,Grep,Glob,Write,Edit" --allowedTools "Read,Grep,Glob,Edit(lab/judge/**)" --strict-mcp-config </dev/null; }
save(){ git add lab/run_build.sh lab/build lab/judge lab/*.py motion/src 2>/dev/null; git commit -q -m "shorts lab: $1

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"; }
probuild(){ env -u ANTHROPIC_AUTH_TOKEN -u ANTHROPIC_BASE_URL -u ANTHROPIC_MODEL -u CLAUDE_CODE_OAUTH_TOKEN -u ANTHROPIC_API_KEY CLAUDE_CONFIG_DIR=$HOME/.claude-pro timeout 5400 ~/.local/bin/claude -p "$RULES
You are Opus and CAN see images with Read: use Read, not lab/look.py.
$1" --model claude-opus-5-5 --permission-mode acceptEdits --tools "Read,Grep,Glob,Write,Edit,Bash" --allowedTools "Read,Grep,Glob,Edit(lab/**),Edit(motion/src/**),Bash(npx tsc:*),Bash(npx remotion:*),Bash(.venv/bin/python:*),Bash(ffmpeg:*),Bash(ffprobe:*),Bash(cd motion:*),Bash(ls:*),Bash(mkdir:*)" --disallowedTools "Bash(git:*),Bash(npm:*)" --strict-mcp-config </dev/null; }
maker(){ # the first Short goes to Pro once LunaRoute has failed; LunaRoute continues if Pro cannot run
  if [ "$1" = planet ] && [ -f lab/build/planet.pro ]; then echo "$(date -Is) planet on Pro" >&2; probuild "$2" || { echo "$(date -Is) Pro did not finish, LunaRoute continues" >&2; luna "$2" "$3"; }; else luna "$2" "$3"; fi; }
step(){ # name, check-path, prompt, model
  [ -f lab/build/$1.done ] && return 0
  for t in 1 2 3 4 5; do [ "$1" = planet ] && [ $t -ge 3 ] && touch lab/build/planet.pro; echo "$(date -Is) $1 try $t"; maker "$1" "$3" "$4" > lab/build/$1.log 2>>lab/build/run.out
    if [ -s "$2" ] && { [ "${2##*.}" != mp4 ] || ffprobe -v error "$2"; }; then touch lab/build/$1.done; save "$1"; return 0; fi; save "$1 wip"; sleep 90; done; echo "FAILED $1"; [ "$1" = kit ] && touch lab/build/planet.pro; return 1; }
if [ ! -s lab/build/refs-plan.md ]; then echo "$(date -Is) refs on Pro"
  pro "Read lab/refs/notes.md and lab/rnd/SUMMARY.md, then look at lab/refs/b2/c11.jpg to c29.jpg (contact sheets; speech is in the matching json, its vision text may be wrong). SAVE after every 4 references. Write lab/judge/refs-plan.md: one line per reference 11-29: what it is, Keep / Test / Drop and why; then at most 12 concrete changes for our five Shorts, only where better than lab/rnd." > lab/build/refs.log 2>&1
  cp lab/judge/refs-plan.md lab/build/refs-plan.md 2>/dev/null; save refs; fi
if ! grep -q '^COMPLETE' lab/judge/kit-art.md 2>/dev/null; then echo "$(date -Is) art direction on Pro"
  pro "You are the art director. Look at lab/out/kit/v1_sheet.jpg (our first test, it looks cheap: bottom third empty, characters cut at the legs, overlapping text, a counter showing 69.4444), lab/out/kit/frame0.png, the reference sheets lab/refs/c1.jpg c3.jpg c6.jpg c8.jpg, and motion/src/lab/kit.tsx. Read lab/rnd/SUMMARY.md and lab/rnd/scripts.md. Write lab/judge/kit-art.md: exact buildable direction (pixel layout filling 1080x1920, palette, character construction, environments, easing, camera moves, texture) and then for each of the 5 Shorts a scene description a stranger would stop for. Concise, at most 250 lines. Last line: COMPLETE" > lab/build/art.log 2>&1; save "art direction"; fi
step kit lab/out/kit/test10.mp4 "Read lab/build/refs-plan.md. Partial work already exists in motion/src/lab and lab/out/kit: continue it, rebuild the look to lab/judge/kit-art.md. Build the shared kit from animation.md (canvas, safe zones, seeded random, labels, counters, burned captions from word timings, pinned question, MODEL tag) in motion/src/lab/, registered from motion/src. Also lab/make_audio.py (Kokoro narration in the voice spec with exact word timings + synthesised sound effects, no music, -14 LUFS) and lab/build_short.py <id> (audio, render, mux, still at frame 0, and a contact sheet with one frame each 1 second at lab/out/<id>/sheet.jpg and frames of the first 3 seconds at lab/out/<id>/hook.jpg). Prove it with a 10-second 1080x1920 test at lab/out/kit/test10.mp4."
if [ ! -f lab/build/kit-verdict.done ] && [ -f lab/out/kit/test10.mp4 ]; then
  ffmpeg -v error -y -i lab/out/kit/test10.mp4 -vf "fps=2,scale=360:-1,tile=5x4" lab/out/kit/verdict.jpg
  pro "Look at lab/out/kit/verdict.jpg (our animation test, 2 frames per second) and lab/judge/kit-art.md. Would it pass as a professional Short? Write lab/judge/kit-verdict.md: reasons, then last line exactly KIT: PASS or KIT: FAIL" > lab/build/kit-verdict.log 2>&1
  grep -q '^KIT: FAIL' lab/judge/kit-verdict.md && touch lab/build/planet.pro
  grep -q '^KIT:' lab/judge/kit-verdict.md && touch lab/build/kit-verdict.done
  echo "$(date -Is) $(tail -1 lab/judge/kit-verdict.md)"; save "kit verdict"; fi
for id in planet tea rain benford zipper; do
  step $id lab/out/$id/final.mp4 "Build the Short '$id' from lab/rnd/scripts.md (planet=S1 tea=L1 rain=E1 benford=I1 zipper=B1), applying lab/build/refs-plan.md, with the kit in motion/src/lab. Real moving animation in every scene, never slides of text. Verify every fact by computing it (lab/facts_$id.py, results to lab/out/$id/facts.json and copied to lab/build/$id-facts.md). Final: lab/out/$id/final.mp4 1080x1920 30fps with audio, plus sheet.jpg, hook.jpg, frame0.png, cover.png, script.txt (with words timings), meta.json (3 hook options, title, description, hashtags). If id is not planet, study the finished planet Short code in motion/src/lab first and match its craft, with a different scene." || continue
  for r in 1 2 3 4; do J=lab/judge/$id-r$r.md
    if [ ! -f lab/judge/$id-r$r.done ]; then
      ffmpeg -v error -y -i lab/out/$id/final.mp4 -vf "fps=2,scale=360:-1,tile=6x5" lab/out/$id/judge_%d.jpg
      ffmpeg -hide_banner -i lab/out/$id/final.mp4 -af loudnorm=print_format=summary,silencedetect=d=0.8 -f null - > lab/out/$id/audio.txt 2>&1
      P="You are the tough, independent judge. Judge Short '$id' with lab/rnd/rubric.md. Look at lab/out/$id/frame0.png, hook.jpg, judge_*.jpg (2 frames per second), audio.txt, script.txt, meta.json, lab/build/$id-facts.md. Be harsh: would a stranger stop scrolling? Does it look professional or like a cheap chart? You cannot hear audio; say so. Write $J: gates, score per area, then the 6 most valuable fixes, exact and buildable. Last line exactly: SCORE: <n> GATES: PASS or FAIL, VERDICT: SHIP or FIX"
      pro "$P" > lab/build/judge-$id-$r.log 2>&1
      grep -q '^SCORE:' $J 2>/dev/null || { echo "Pro judge unavailable for $id r$r, using LunaRoute"; luna "$P You cannot Read images: inspect every one with lab/look.py." glm-5.3 >> lab/build/judge-$id-$r.log 2>&1; }
      grep -q '^SCORE:' $J 2>/dev/null && touch lab/judge/$id-r$r.done; save "judge $id round $r"
    fi
    L=$(grep '^SCORE:' $J 2>/dev/null | tail -1); echo "$(date -Is) $id r$r $L"
    cp -n lab/out/$id/final.mp4 lab/out/$id/r$r.mp4
    case "$L" in *"VERDICT: SHIP"*) break;; esac
    [ $id = planet ] && [ -n "$L" ] && touch lab/build/planet.pro
    [ -z "$L" ] && break; [ $r = 4 ] && break
    if [ ! -f lab/build/$id-fix$r.done ]; then maker $id "Improve Short '$id': apply the fixes in $J (all earlier rounds too, do not undo them), re-render lab/out/$id/final.mp4 and all its side files (sheet, hook, frame0, cover, script, meta, facts)." > lab/build/$id-fix$r.log 2>>lab/build/run.out; touch lab/build/$id-fix$r.done; save "fix $id round $r"; fi
  done
done
echo "$(date -Is) ALL DONE"
