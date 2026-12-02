# hooks.md: first 2 s, retention, loops, endings

Scope: one master style for 25-40 s, 2D code-animated (Remotion) Shorts with a Kokoro voice. Target 10k views per Short (a target, not a promise).

Evidence labels: **strong** = a YouTube primary source (Help Center, YouTube blog, YouTube staff on record) or our own data with n >= 30. **weak** = vendor or creator blogs, single cases, or our own inference. YouTube publishes no Shorts benchmarks, so any threshold here that does not come from our own data is weak.

## 1. What is known (strong)
- The feed's first test is binary. Studio's "How many chose to view" metric is the share of viewers who viewed the Short instead of swiping away. It is the only Shorts metric about the hook. [YouTube Help 12942217, 9314355]
- Each Short goes first to a seed audience. Reach then widens or tapers with how those viewers respond, and early views can fade. "The audience is the algorithm." There is no ideal length: "To what length do you need to tell your story?" [Todd Sherman, Shorts product lead, Creator Insider Q&A 2023-08-23; TechCrunch 2023-08-25]
- Posting time does not matter except for news. Deleting a flopped Short and re-posting it can be treated as spam. [same]
- Custom thumbnails are rarely seen in the feed, so the first frame is the real cover. [Sherman; YouTube blog "Shorts deep dive" 2025-01-28]
- Since 2025-03-31 every start and every replay counts as a public view, with no minimum watch time. Monetisation still uses engaged views. So loops raise public views directly. [TechCrunch 2025-03-26, reporting YouTube]
- Since 2026-10-01 Shorts recommendations favour original content, and re-uploads lose reach. Our code-built animations are original. Keep every Short visibly its own piece, not a template swap. [YouTube Help Community post, reported by SEJ and Social Media Today]
- Our own data (growth-log round 2b, n=72): Shorts above 70% viewed had a median of 69 views, against 16.5 for those below 50%. Every top-ten Short named a concrete thing in its first sentence. Every bottom-ten Short opened on an abstraction. Retention was the only trait that correlated with views, and only weakly (r=0.18).
- Our own data (2026-12-02, Ten Tongues): Shorts under 30 s had a median of 27 views (n=31), against 20 for 30-35 s Shorts (n=77). The day-one leaders on two channels had search-shaped titles. This is medium-strength evidence: the results are confounded by language and word.

## 2. Weak but consistent (use as defaults, then test)
- Creators and vendors describe a 1-3 s decision window. "You have one second to hook someone." [Jenny Hoyos, creator, on the YouTube blog 2025-01-28]
- Completion targets of 65-90% for Shorts under 30 s are vendor figures. [vidIQ, 1of10, Opus, Hoyos recaps] Hoyos is also reported to say retention matters less than people think, so the sources conflict.
- A loop ending (the last frame flows into the first) is widely recommended. vidIQ attributes the advice to YouTube's 2021 Shorts Report, which I could not verify.
- End cards, "subscribe" outros and fades to black are widely called retention leaks. No controlled study exists.
- Sound: the in-app Shorts feed plays sound, but many people watch with their phone silent. I found no official numbers. Design so the video works muted, with the question always on screen. This rule is free to follow.
- Curiosity is strongest when the viewer can almost guess the answer: Loewenstein's information-gap theory (1994), and the inverted U between curiosity and confidence in Kang et al. (2009). **strong (lab psychology), weak as applied to the feed.** Rule: pose a question with two plausible answers, not an unknowable one.

## 3. What the 8 reference Shorts do (owner refs, observed)
- In all 8, frame 1 already contains the full premise: a question headline at the top plus the scene that answers it. Nothing fades in from black.
- 6 of 8 set up a two-way contrast: two forests, expectation vs reality, two cars, plan vs actual, two characters, rules vs people. Three of them (c1, c2, c3) show it as literal stacked panels.
- Live counters change from the first second: TREES 52%, fences painted, ACTUAL: 5 min, commute minutes. The number is the plot.
- 5 of 8 are watch-only or mostly watch-only. The talking ones run at 177-182 wpm.
- The reveal comes in the last 15-20%, as a captioned verdict ("The protected one burned down 4 times").
- 4 of 8 (c2, c4, c7, c8) end on a 1-2 s darkened Instagram handle card. That is an Instagram habit, and **we drop it**. The heater Short (c3) returns to its opening frame, which is the loop we copy. Copy the structure, never the art, characters or song.

## 4. Master hook spec (first 2 s)
Frame 0 (t=0.00 s) is the cover and must already show all of the following:
1. **The question, as on-screen text**: 4-9 words, ending in "?" and naming a concrete subject. Example: "Which forest burns down?" not "Fire is complicated". Put it in the upper title zone (layout in animation.md).
2. **The two options, visible**: two labelled panels, or one scene with two labelled agents. The labels are 1-3 words each (EVERY FIRE BURNS / 99 IN 100 PUT OUT).
3. **Motion already running**: something moves by frame 3 (0.1 s at 30 fps), such as a counter ticking, agents moving or a spark. Never a static title card, a logo, or a fade in.
4. **One live number** per panel, starting in the first second.
- Spoken line (when the Short talks): it starts at t <= 0.2 s, says the same question as the on-screen text or a 6-12-word setup that ends on it, and is finished by about 2.5 s. Hook speed is -6% (EV `hook_rate`), then normal speed.
- Banned openers: "Did you know", "In this video", "Here's why", "Let me explain", greetings, channel names, any abstraction without a named thing.
- Hook types that fit our scenes, in order of preference:
  - (a) **Who's right?** "You do X. Your friend does Y. Who's right?" (from c3)
  - (b) **Prediction**: "Which one ___?" with both options on screen (from c1 and c6).
  - (c) **Contradiction**: "Grown sunflowers don't follow the sun. Why?" (from c5)
  - (d) **Expectation vs reality**: "New tool. You'll finish early, right?" (from c2 and c4)
  - (e) **Language**: "How do you say ___ in ___?", with the search phrase on screen. Our best Short ever, Moon in Japanese, used this shape.

## 5. Retention spine (25-40 s)
| beat | time | job | rule |
|---|---|---|---|
| Hook | 0-2.5 s | question + both options + motion | section 4 |
| Commit | 2.5-6 s | the viewer silently picks an answer | show the "obvious" answer winning first |
| Run | 6 s to about 70% | the simulation plays and the counter moves | a visible change at least every 2-3 s (cut, label, number jump, speed-up badge "▶▶ YEAR 120") |
| Turn | about 70-80% | the counter flips against the obvious answer | the one surprise, shown before it is said |
| Verdict | last 3-5 s | one plain caption sentence with the number | e.g. "The protected one burned down 4 times." |
| Loop | last 0.5 s | return to the frame-0 layout | section 6 |
- One idea per Short. The payoff number appears before 85% of the runtime, never after a pause.
- Watch-only mode: one caption line at most every 3-4 s, 3-9 words each. Talk mode: 160-180 wpm, 2-3 word burned captions (already in the pipeline).
- Length default: aim for 25-32 s; use 40 s only when the simulation needs it. Our only length data favours under 30 s (weak).
- Speed-ups are labelled ("▶▶ 100 years"), so the viewer stays oriented and does not swipe.
- No dead air longer than 1.0 s without motion or a number change. QA can test this by checking frame-difference stillness, which the pipeline already does.

## 6. Loops and endings
- **Seam loop (default)**: the last 0.5-1.0 s animates back to frame 0's layout, with the same question headline and both panels reset. The narration's last word leads into the opening question. Example: "...so who's right? / You leave the heater off..." The audio has to sound smooth across the cut, so end on silence or a sound effect, not mid-word. **weak** for retention. It is **strong** that a replay counts as a view.
- **Question loop (alternative)**: end on the opening question re-asked with the answer now known ("Still think the bottom forest is safer?"). This also invites comments.
- Never use an end card, a channel handle, a "subscribe", a fade to black, or a "link in bio". Put the channel identity in a small persistent label instead (top centre, as the refs do with "BRAESS PARADOX").
- Comment prompts go in the pinned comment and the description, not in the final seconds. The exception is the question loop above.

## 7. Pass/fail checks for each render (feed into rubric.md)
- PASS: the question text and both labelled options are readable at frame 0. FAIL: frame 0 is a title card, black, a logo or a blank scene.
- PASS: motion within 0.1 s, and a number visible within 1 s. FAIL: the first movement comes after 0.5 s.
- PASS: speech (if any) starts by 0.2 s and names the subject in its first 3 words. FAIL: a greeting or "Did you know".
- PASS: the twist is shown on screen before narration states it, in the last 30%. FAIL: the answer is given away in the hook or arrives after 90%.
- PASS: the final frame matches the frame-0 layout, with no outro. FAIL: a handle card, a subscribe ask, or black frames.
- PASS: no stretch longer than 1 s without change. FAIL: a frozen tail while the voice finishes.

## 8. What to measure (Studio only, owner reads)
- "Viewed vs swiped away" for each Short. Compare hook types (a)-(e) on at least 10 Shorts each before ranking them.
- Average percentage viewed above 100% means people are rewatching. Check whether seam-loop Shorts beat question-loop Shorts.
- Retention graph: a drop in the first 2 s means fix the frame-0 spec. A mid-video slump means the Run beat is too slow.

## Uncertainties
- There are no official thresholds for swipe rate or completion. Every % target above is a vendor number or our own small sample.
- I could not verify the claim that YouTube's 2021 Shorts Report recommended loops, or any official figure for sound-off viewing.
- I could only read the 2026-10-01 originality post through press reports. YouTube has not said how it judges near-identical templated Shorts.
- Our own retention-to-views link is weak (r=0.18, n=72). It comes from stock-footage Shorts, not from this animated format.

Sources: [YouTube Help: Shorts analytics](https://support.google.com/youtube/answer/12942217) · [YouTube Help: reach](https://support.google.com/youtube/answer/9314355) · [TechCrunch on the Sherman Q&A, 2023](https://techcrunch.com/2023/08/25/youtube-demystifies-the-shorts-algorithm-views-and-answers-other-creator-questions/) · [YouTube blog: Shorts deep dive, 2025](https://blog.youtube/creator-and-artist-stories/youtube-shorts-deep-dive/) · [YouTube blog: five tips](https://blog.youtube/creator-and-artist-stories/five-tips-to-master-shorts/) · [TechCrunch: view counting, 2025](https://techcrunch.com/2025/03/26/youtube-is-changing-how-youtube-shorts-views-are-counted) · [SEJ: original Shorts, 2026](https://searchenginejournal.com/youtube-original-shorts-reposted-clips-reach/591774/) · [Social Media Today: originality update](https://www.socialmediatoday.com/news/youtube-updates-shorts-algorithm-to-put-more-focus-on-original-content/) · [vidIQ: looping](https://vidiq.com/blog/post/double-youtube-watch-time-looping-shorts) · [1of10: Shorts analytics](https://1of10.com/blog/youtube-shorts-analytics/) · [Golman & Loewenstein: information gaps](https://www.cmu.edu/dietrich/sds/docs/golman/Information%20Gaps--Golman%20and%20Loewenstein.pdf) · [PMC curiosity review](https://pmc.ncbi.nlm.nih.gov/articles/PMC10243256) · docs/growth-log.md (round 2b, 2026-12-02) · lab/refs/

COMPLETE
