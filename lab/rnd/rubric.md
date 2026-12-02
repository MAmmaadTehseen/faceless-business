# rubric.md: blind judge rubric for the master Short

Scope: judge one rendered 25-40 s Short (MP4 plus its title, description and thumbnail) before release. The rubric draws only on the checks already written in hooks.md s7, voice.md s6, covers.md s6, seo.md s8, animation.md s10 and scripts.md s0. Evidence labels as in hooks.md: **strong** = YouTube/Google primary source, a peer-reviewed method, or our own data with n >= 30. **weak** = craft defaults, ref observations or our own inference. The area weights and the ship line are **weak**: we chose them, and no study links a rubric score to Shorts views. Section 5 says how to test them against Studio.

## 0. How to judge blind
- **What the judge sees:** the MP4 file under a random id, the title, the description and the thumbnail. Hidden: the hook arm (H1/H2/H3), the voice name, the scene-type build order, earlier scores, and whether the Short is ours or a calibration anchor.
- **Order:** (1) frame 0 only, as a still at 0.19x scale (205x365 px) and at full size. (2) The first 3 s muted, once. (3) The whole Short muted. (4) The whole Short with sound, twice in a row, to hear the loop seam. (5) The metadata. Score each area right after the step that informs it. Don't go back and raise an earlier score once the answer is known. The hook areas are judged as a viewer who doesn't know the answer.
- **Judges:** two per Short. Use the owner plus one other person, or one human plus a vision-model judge. A model judge gets the same order (frames, then the transcript with word timings, then metadata) and never sees a human's score. Model judges are known to favour the first option shown and longer answers (position and verbosity bias; Zheng et al., NeurIPS 2023, **strong**). So when two Shorts are compared, run both orders, and have the model score one area per call from this file's text, not "overall quality".
- **Disagreement:** if the two judges differ by 3 or more points on an area, a third judge scores that area, and the median counts. Otherwise use the mean.
- **Calibration:** before the first batch, and again every 20 Shorts, both judges score the same 3 anchors: one Short built to fail (a title card at frame 0, an answer in the title, an end card), one built to the spec, and one real published Short from our old stock-footage channels. Agreement target: ICC >= 0.75 on the 100-point total, which counts as "good" by Koo & Li (2016, **strong** as a method). Below that, reword the rubric line that caused the split. Don't just average it away.
- **Automated first:** every check marked [auto] runs in the pipeline QA before any human looks. Humans only score Shorts that pass every gate.

## 1. Gates (any FAIL means the Short does not ship and is not scored)
| # | gate | source | how |
|---|---|---|---|
| G1 | Every on-screen number and spoken fact matches a cited source or the sim's own final state. A [sim] number shows the MODEL label | animation.md s0; scripts.md s0 | [auto] script vs sim; human checks the fact table |
| G2 | No music track, song, melody or library audio. Only synthesised SFX | voice.md s5; Help 12504220 (**strong**) | listen |
| G3 | No copied character, art, layout art, logo or song from the refs or any known video. No 3D, isometric view, textured sphere or stock clip | brief; animation.md s10 | look |
| G4 | The title passes `BANNED_TITLE`. No medical, finance or income claim | seo.md s6 | [auto] |
| G5 | No text or number at x > 888, y > 1460, or y < 200 (the series chip is the only exception) | covers.md s3 | [auto] pixel mask |
| G6 | Same seed, same frames (5 sampled frames byte-identical) | animation.md s10 | [auto] |
| G7 | Not a label-swap: the same sim and layout has not shipped on this channel in the last 7 days, and the scene type differs from the previous Short | seo.md s4; animation.md s9; 2026-10-01 originality update (**strong** that it exists, **weak** on where the line sits) | [auto] from the release log |
| G8 | The answer is not in the title, the frame-0 headline or the thumbnail (language Shorts are the exception: the native word may appear) | seo.md s2; covers.md s4 | look |

## 2. Ten areas, 10 points each (total 100)
Score each sub-item as full points or 0. Half points are allowed only where a line says "partial". [auto] items come from QA, so the judge copies the value instead of guessing it. Examples use the five scripts in scripts.md: S1 planets, L1 tea, E1 rain, I1 Benford, B1 zipper.

### A1. Frame 0 = cover (judge at step 1)
| pts | earns it when |
|---|---|
| 3 | The headline is a 4-9-word question, ends in "?", names a concrete subject and sits in y 288-520 |
| 2 | Both options are visible and labelled (1-3 words each, in their option colours) |
| 2 | [auto] The sim is already running: frame 0 differs from frame 3, and the counters are non-zero |
| 2 | At 0.19x the headline reads and the two options are distinguishable without squinting (partial: 1 if only one of these holds) |
| 1 | One dominant contrast. The eye finds the difference in one glance, with no dashboard |
- PASS (10): S1, with "Closest to Earth: Venus or Mercury?", two orbit panels, Venus's short orange line, NOW 0.28 vs 0.9x.
- FAIL (2): a dark card saying "Space is weird" that fades in, with a logo top right. It has no options and no motion, and a mark sits under the right UI column.

### A2. First 2.5 s, the hook (steps 2 and 4)
| pts | earns it when |
|---|---|
| 3 | The judge silently picks an answer by 2.5 s, and both answers seemed plausible. The judge writes the pick down before step 3 |
| 2 | [auto] Speech starts by 0.2 s and names the subject in its first 3 words. Watch-only mode: the question text is readable at frame 0 |
| 2 | The spoken hook says the headline's question, or a 6-12-word setup that ends on it, and finishes by about 3 s |
| 1 | [auto] Motion by frame 3 and a live number by 1.0 s |
| 1 | No banned opener: "Did you know", "In this video", "Here's why", a greeting, the channel name |
| 1 | The hook type (a)-(e) from hooks.md s4 fits the idea (e.g. a "who's right" for a two-person choice) |
- PASS: E1 H1, "You walk. Your friend runs. Who gets wetter?" A judge can commit to either the runner or the walker, and both picks feel reasonable.
- FAIL: "Did you know there's a law about numbers that most people have never heard of?" It has no subject, no options, and nothing for the viewer to commit to.

### A3. Retention spine (step 3)
| pts | earns it when |
|---|---|
| 3 | [auto] No 1.0 s window without visible change, and a new event (cut, label, number jump, ▶▶) every 2-3 s |
| 2 | The Commit beat (about 2.5-6 s) shows the "obvious" answer winning first |
| 2 | One idea only. No second fact is bolted on before the verdict (a one-line coda in the loop is fine) |
| 2 | 25-40 s, and the Run beat earns its length: cutting any 3 s would lose information (partial: 1 if 1 cut is possible) |
| 1 | Every speed-up is labelled (▶▶ ×N, YEAR N), so time jumps never confuse |
- PASS: B1, where each beat adds one new thing: polite early merge, ▶▶ ×4, the empty lane, two full lanes, diverging chips.
- FAIL: a 38 s Short where 6 s of the voice explains the history of the law over a still graph while the counters wait.

### A4. Turn and verdict (step 3, then 4)
| pts | earns it when |
|---|---|
| 3 | The flip is **shown before it is said**: a counter crosses, a route lights or a bar passes, and the voice names it at least 0.3 s later |
| 2 | The Turn lands at 70-85% of the runtime, and the payoff number appears before 85% |
| 2 | The verdict is one plain sentence with the number, and that number is in #F0E442 on the `VerdictCard` |
| 2 | Surprise: the judge's step-2 pick was wrong, or the answer was more precise than the pick (e.g. "drier, but only by a quarter") |
| 1 | The 0.3-0.4 s pre-verdict silence exists while something on screen keeps moving |
- PASS: S1, where the two AVG chips visibly cross with a border flash, "There. They've crossed." follows, then "Mercury 1.04 AU vs Venus 1.14 AU".
- FAIL: the voice says "It's actually Mercury!" at 8 s, then the animation spends 20 s proving it. The surprise is spent before the proof.

### A5. Loop and ending (step 4)
| pts | earns it when |
|---|---|
| 3 | [auto] The last frame differs from frame 0 by under 3% of pixels |
| 3 | No end card, handle, "subscribe", "link in bio", fade to black or freeze |
| 2 | The last spoken line leads into the opening question ("So next time... walk, or run?" / "You walk...") |
| 2 | The audio at the seam is continuous, with no click, cut word or level jump, over two straight plays |
- PASS: L1, where the routes un-draw into China, the counters reset to 0, and "...is it chai, or tea?" leads into "Why is tea 'chai' here...".
- FAIL: the verdict, then 1.5 s of a darkened card with the channel name and a "follow for more". This is the c2/c4 Instagram habit we dropped.

### A6. Truth and honesty (step 5, with the fact table)
G1 has already confirmed that the numbers match. This area scores whether they are framed honestly.
| pts | earns it when |
|---|---|
| 3 | Every claim is hedged as its source hedges it ("up to 40%", "in our model", "on average") |
| 2 | Toy-model limits are visible: MODEL on screen whenever a [sim] number is shown, plus the assumptions in the description |
| 2 | The headline claim rests on a **strong** source (paper, agency, primary dataset), and it is listed in the description |
| 2 | The thumbnail shows a state that really happens in the video, with its real numbers, before the turn |
| 1 | The exception or limit is said or shown (light traffic: merge early; wind from behind) |
- PASS: B1, "Minnesota's transport department says up to forty percent shorter. In light traffic, though, merge early."
- FAIL: "Zipper merging cuts traffic jams by 40%", with the sim tuned to exactly 40% and no MODEL label. That turns a ceiling into a typical value and passes a model off as data.

### A7. Voice and sound (step 4)
| pts | earns it when |
|---|---|
| 3 | Every name, number, unit and native word is pronounced correctly (Mercury, Amoy, Macao, Benford, चाय). One misread costs all 3 |
| 2 | [auto] The body runs at 150-190 wpm from word timings, and no internal pause is longer than 0.6 s outside the pre-verdict gap |
| 2 | SFX mark events (cut whoosh, counter tick of at most 8/s, low hit on the Turn), are ducked 6 dB under speech, and never cover a spoken key number |
| 1 | [auto] About -14 LUFS integrated, peaks at or below -1 dBTP, with no clipping |
| 1 | The voice is the channel's fixed voice and is not used by another network channel |
| 1 | It sounds like a person explaining: the stress falls on the number or name at the end of each sentence, and no line sounds pasted in (a 3-word line synthesised alone) |
- PASS: I1, where "To go from one million to two, a country has to double" stresses "double", and "Pakistan" is clear.
- FAIL: Kokoro reads "1.04 AU" as "one point oh four ay you", or the hook is noticeably slower and a different timbre because it was synthesised alone.

### A8. Muted legibility and layout (steps 1-3)
| pts | earns it when |
|---|---|
| 3 | Muted, the judge can state the question and the verdict from the screen alone |
| 2 | All text sits on a solid plate or flat background with contrast of at least 7:1. No text sits over the moving sim |
| 2 | Each on-screen line holds for at least max(1.2 s, characters/17). No line flashes by |
| 2 | The option colours are distinct under a deuteranopia simulation and never swap mid-Short. No text is below 32 px |
| 1 | The captions are 2-3 words in the band at y 1260-1460, with the spoken word highlighted |
- PASS: E1 muted, where the headline, `WALK 84 > RUN 83` and the verdict card "Run: about 27% fewer drops" tell the whole story.
- FAIL: the verdict number exists only in the voice, while the screen shows a generic "Surprising, right?".

### A9. Animation craft and originality (step 3)
| pts | earns it when |
|---|---|
| 3 | Originality: comparing this Short muted with the channel's last 3 Shorts, the judge can tell them apart within 1 s. A different world, glyphs and subject, not swapped labels on the same art |
| 2 | The mechanism reads at a glance: a viewer could explain *why* the answer happens from the picture (an empty lane, an orbit swinging away, the time under the sky) |
| 2 | One focal change at a time, with at most 2 simultaneous moves, so the eye never has to choose |
| 2 | Motion follows the tokens: ease-out entrances, no bounce on text, no fades to black, hard cuts or 15-frame slides between beats |
| 1 | The counters use tabular figures, update at most 10 times a second, and their digits never jitter |
- PASS: L1, where a map, routes and word chips look nothing like the S1 orbits or the B1 roads, and the route itself *is* the explanation.
- FAIL: the B1 road layout with "LANE" relabelled "QUEUE" for a supermarket idea the same week. G7 may miss it if the sim id differs, so the judge catches it here.

### A10. Title, cover and metadata (step 5)
| pts | earns it when |
|---|---|
| 3 | The search phrase sits in the first 40 characters and names a concrete subject. No hashtags, emoji or #shorts in the title |
| 2 | The autocomplete check for the core phrase is logged with its D score (ideas.md s1) |
| 2 | The title, the frame-0 headline and the thumbnail make the same claim and none gives the answer away |
| 2 | Description line 1 has the phrase and subject. Then the verdict, the sources, the footer "Animation made in code. Narration is AI-generated." and 2-3 relevant hashtags |
| 1 | The thumbnail is 2160x3840, keeps important content inside y 240-1680, and is set after processing (not at insert) |
- PASS: B1, "Zipper merge or early merge?" (27 characters), with the thumbnail at the 15 s state and the description citing MnDOT.
- FAIL: "The Rude Driver Was Right All Along 🤯 #shorts". The keyword is missing, an emoji and a hashtag are in the title, and it gives away the answer.

## 3. Ship rule (weak, our own line)
- **Ship:** all gates pass, the total is at least 75, no area is below 6, and A1, A2 and A6 are each at least 7. Those three areas carry the feed's first test (viewed vs swiped, **strong** that it is the hook metric, Help 12942217) and the channel's trust.
- **Fix and rescore:** a total of 60-74, or any area at 4-5. Fix only the failed sub-items and rescore only those areas, with the same judges.
- **Drop the idea:** a total under 60, A4 under 5 (no real turn), or A6 under 5. A weak turn or a shaky truth can't be fixed in the edit.
- **Hook A/B arms (H2/H3)** reuse the H1 score for everything except A2 and A7, which are scored again.
- **A pass is not a views forecast.** Our old Shorts would mostly have failed A1, A4, A5 and A9, but the rubric has never been run against outcomes (section 5).

## 4. Score sheet (one row per judge per Short; save as CSV in the run folder)
`short_id, judge, judge_type(human|model), gates(G1..G8 pass/fail), A1..A10, total, step2_pick, step2_pick_correct(y/n), notes_on_any_area_below_7`
- `step2_pick` is kept because it feeds A2 and A4 and is the cheapest proxy for the Gap score in ideas.md. Over a batch, a pick that is wrong 40-70% of the time means the question is well balanced. Always right means no surprise; always wrong means a trick question. **weak.**

## 5. Checking the rubric against reality
- After **30 shipped Shorts**, the owner reads Studio for each one: "viewed vs swiped away", average % viewed, and views at 7 days. Compute the Spearman correlation of each area score and the total with each metric. With n = 30, |rho| must reach about 0.36 to be significant at p < 0.05 (two-sided), so smaller links are noise at this size. **strong** as a method.
- **Re-weight one step at a time:** an area with |rho| under 0.1 on all three metrics after 60 Shorts drops to 5 points. An area that predicts best gains 5. Log each change in docs/growth-log.md with its n. Keep the gates and A6 whatever the correlations say: they protect the channel, not the views.
- **Expect weak links.** Our only earlier retention-to-views correlation was r = 0.18 (n = 72, stock-footage Shorts, growth-log round 2b). Topic and demand may matter more than craft. If the total doesn't correlate with views by 60 Shorts, use the rubric as a quality floor, and pick ideas on D and G (ideas.md) instead.
- **Model judge check:** on the first 20 Shorts, compare the model's area scores with the human median. Only automate an area where the two agree to within 2 points on at least 80% of Shorts.

## Uncertainties
- The weights, the 75-point ship line and the area minimums are our choices. Nothing ties them to views yet; section 5 is the only test.
- The thresholds inherited from the other files are mostly **weak**: the UI zones x 888 / y 1460, the 3% loop seam, 150-190 wpm, 17 cps, the 0.19x tile scale and -14 LUFS.
- A judge who has read the script can't score A2 and A4 blind. The second judge must not have seen the scripts, and the owner should judge the hook areas only on Shorts they didn't write or review.
- Model-judge bias is documented for text answers. How well a vision model judges motion, timing and audio is untested. That is why model scores start as advisory.
- n = 30 shows only large effects. With 1 Short a day, the first real check is about a month away.

Sources: [YouTube Help: Shorts analytics, viewed vs swiped](https://support.google.com/youtube/answer/12942217) · [YouTube Help: Shorts revenue sharing (music)](https://support.google.com/youtube/answer/12504220) · [YouTube Help: spam and deceptive practices](https://support.google.com/youtube/answer/2801973) · [YouTube Help: YPP policies (inauthentic content)](https://support.google.com/youtube/answer/1311392) · [Zheng et al. 2023, Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena](https://arxiv.org/abs/2306.05685) · [Koo & Li 2016, ICC guideline, J. Chiropractic Medicine](https://pmc.ncbi.nlm.nih.gov/articles/PMC4913118/) · docs/growth-log.md (round 2b) · lab/rnd/hooks.md, voice.md, covers.md, seo.md, animation.md, ideas.md, scripts.md

COMPLETE

