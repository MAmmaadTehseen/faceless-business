# Long videos for AI Shift Daily and the cartoon channel (plan, 2026-12-11)

Status: plan only. Nothing is built for long videos yet and nothing goes live without the owner's go.

## Main decision: Shorts are re-rendered, not cropped
Both channels draw every frame in code (Remotion scenes from a JSON plan). So a Short "cut" from a long video is the
same segment data rendered again at 1080x1920 with its own vertical layout. That is sharper and better framed than
cropping a 16:9 frame (cropping cuts characters and cards in half). The long video is built from segments that are
each written to stand alone, so every segment can become a Short with no extra script.

claude-shorts (github.com/AgriciDaniel/claude-shorts, MIT licence, ok for commercial use if the licence notice is
kept) is for footage we did NOT render ourselves: transcribe -> pick segments -> snap cuts to sentence ends -> crop to
vertical -> animated captions. It is built as an interactive Claude Code skill (Claude scores the segments, a human
approves them). Test result on a GitHub runner: see "claude-shorts test" below.

## AI Shift Daily: weekly roundup
- Length: 6-8 minutes, 16:9, once a week (Sunday), on top of the Short every 2 days.
- Structure:
  1. Cold open (15 s): the week's biggest change, acted out (someone trying it on a laptop/phone).
  2. 5-7 segments, 50-70 s each, one official update per segment: what changed -> who gets it (only as the page
     says) -> how to try it in one step -> a verbatim quote card from the company's own page.
  3. "Try this week" recap (30 s): one line per segment.
  4. Close: one comment question, follow line, "Independent channel, not affiliated with any AI company".
- Same fact rules as the Shorts: every fact a word-for-word quote from the official page, checked in code; two fact
  checks; final judge >= 75 on the whole video.
- Shorts from it: each segment is already a standalone 45-60 s piece; re-render the best 2 vertically (judge picks).
  The Short-every-2-days pace stays; the week's long video reuses the week's checked facts plus deeper how-to steps.
- Cost estimate: script/scenes on free LunaRoute; Claude only for the fact check and the final judge,
  about $0.40-0.60 per long video once the API has credit (one long frame sheet for the judge is the big item).
- Hub: the long video embeds on a weekly /go roundup page with all official links.

## Cartoon channel: episodes
- Length: 3-4 minute new episode every week (one series per episode), 16:9, plus later an 8-10 minute
  "best of the month" compilation of the Shorts (compilations are how the big wordless channels fill long-form).
- Structure of an episode: three acts of 60-80 s, each act a complete gag chain with its own setup and button
  (the same beat grammar as the Shorts: conflict visible in the first second, escalation, twist, end gag), linked
  by one running goal (the crab guards the kiosk all day; the kettle tries to sleep until morning).
- Shorts from it: each act is re-rendered vertically as a 25-40 s Short (the engine's camera already frames for
  portrait). So one episode gives three Shorts, which covers the every-2-days pace for almost a week.
- Judge: the same vision judge per act (>= 75) and once on the whole episode for flow.
- Cost: story on free GLM; judge + repair are the only paid calls, about $0.15-0.25 per act today, so roughly
  $0.50-0.80 per episode incl. the three Shorts.
- claude-shorts does not fit here: it picks clips from the speech transcript and the cartoon has no speech.

## claude-shorts test
Run 48782887049 (workflow longcut-test.yml, branch claude/aishift-acting), 2026-12-11. Input: NASA's public-domain
"The Journey of Artemis I" (about 5.5 min, 16:9). claude-shorts pinned at a369fad, MIT licence (keep the notice).
The interactive "Claude scores and a human approves" step was replaced by `lab/longcut/pick.py` (one free GLM call,
same 5-part rubric, code checks for 15-55 s, no overlaps, hooks of 7 words or fewer).

| step | seconds (4-core runner, CPU) |
|---|---|
| transcribe (whisper small) | 66 |
| detect content type | 4 |
| pick (GLM, free) | 22 |
| snap to sentence/scene edges | 25 |
| cut clips + reframe | 7 |
| render captions (Remotion) | 219 |
| export (YouTube preset) | 112 |
| **total** | **~7.5 min, $0.00** |

Picks (scores 80-88): the "taller than the Statue of Liberty / 450 elephants" size segment (20.6 s), the countdown
and liftoff (19.7 s), the reentry at 25,000 mph (16.5 s). All three are self-contained and have a real payoff, so
the picking works unattended.

The finished files are not good enough to post. Detected as "screen" content, so the 16:9 picture sits as a small
band with large black areas. The hook title is tiny, and one caption line ran off the frame ("ARTEMIS ROCKET SYSTEM").

Verdict: use claude-shorts' transcribe + pick + snap steps (or our own picker on the segment data) to choose
moments from a long video, and re-render each chosen moment vertically in our own engine, as planned above.
Do not use its reframe/caption render for our channels. Not used for the wordless cartoon (no speech to pick from).
