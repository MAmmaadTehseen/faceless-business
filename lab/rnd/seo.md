# seo.md: titles, descriptions, search, cadence, starting reach, policy risk, YPP in Pakistan

Scope: the master 25-40 s 2D-animated Short (hooks.md, voice.md, covers.md). Evidence labels as in hooks.md: **strong** = YouTube/Google primary source, or our own data with n >= 30; **weak** = vendor or creator claims, single cases, our inference. YouTube publishes no Shorts title or search benchmarks, so any title length or count that is not a Google limit is weak.

## 1. What is known
- **Search ranking inputs (official):** relevance ("how well the title, tags, description, and video content match your search query"), engagement (watch time for that query) and quality (expertise, authority, trust). Results are personalised. The page does not mention Shorts. **strong** (Help 16090438).
- **Feed vs search:** the feed is personalised and learns from how a Short performs with the viewers it was shown to (watch, ignore, "not interested"). **strong** (Help 16089387). Each Short gets a seed audience, then widens or tapers. Posting time does not matter except for news. Do not delete and re-post, which can be treated as spam. "Quality over quantity." **strong** (Sherman, Creator Insider 2023, via TechCrunch).
- **Search does matter for us:** Escape Velocity's Shorts got 14% of views from YouTube search and 83.4% from the feed (28 days to 2026-11-24). **strong** for that channel.
- **Search-shaped titles win day one (our data):** "How to Say Moon in Japanese (tsuki)" reached 865 views at 2 days, the fastest Short the network has had. Future Work's "2 billion logins sat in an open database" and "Snowflake wasn't hacked. Logins were." got 111-115 views at 0.4 days, against 44-45 for sibling Shorts from the same video. Ten Tongues' "How to Say" title A/B is not yet judged (it closes 2026-12-04). **weak** (single cases, confounded by language and word).
- **Surface traits don't predict views (our data):** title length, numbers in titles and questions in titles all correlate with views at about zero (n=72). **strong** as a null result. It means the content of the title matters, not its form.
- **Hashtags (official):** up to 3 hashtags appear above the title. More than 60 means all of them are ignored. Hashtags unrelated to the video can get it removed. **strong** (Help 6390658). Sherman: hashtags "can be useful", but the effect is hard to generalise.
- **Descriptions (official):** keywords in the description help viewers find the video through search. **strong** (Help 12948449).
- **Title display:** the mobile Shorts feed truncates titles at about 40 characters, desktop at about 55-70. The hard limit is 100. **weak** (vidIQ, unsourced; the 100-character limit is a known Studio limit).

## 2. Title spec
1. **The search phrase comes first, inside 40 characters.** Write the words a viewer would type. Example: "How to say moon in Japanese", "Car heater off or on: which saves fuel?". The keyword must sit inside the visible 40 characters.
2. **The title is the question; the frame-0 headline is its short form.** Both make the same claim (playbook items 4 and 13). Headline: "Heater OFF or FULL?" Title: "Car heater off or full: which saves fuel?"
3. **Never put the answer in the title.** The answer is the Turn beat (hooks.md section 5). Exception: language Shorts, where the native word is the payoff and is searched. Keep "(tsuki)" there.
4. **Name the concrete subject:** a named thing, place, mission, law or word. No abstractions. This matches the top-ten/bottom-ten finding in growth-log round 2b.
5. **No hashtags, emoji or "#shorts" in the title.** They push the keyword past 40 characters. A vertical video of 3 minutes or less is a Short without any tag. **weak.**
6. Keep the `BANNED_TITLE` regex (income, medical, "while you sleep"). No ALL CAPS, no "you won't believe". Misleading titles break YouTube's policy on misleading metadata. **strong** (spam policy, Help 2801973).
7. **Templates by vertical** (fill only with a phrase you have checked in YouTube autocomplete):

| vertical | template | example |
|---|---|---|
| languages | How to say [word] in [language] | How to say moon in Japanese |
| everyday science | [Thing]: [A] or [B]? | Car heater: off or full? |
| ideas | [Named law]: [counter-intuitive claim] | Braess paradox: one more road, worse traffic |
| space | Why does [named object] [surprising fact]? | Why does Venus spin backwards? |
| behaviour | Why do [people/crowds] [observed act]? | Why do crowds copy each other? |

- **Demand check (required):** before an idea is scripted, check that the title's core phrase (2-5 words) shows up in YouTube autocomplete. The pipeline already scores this for Ten Tongues (the demand table). The first demand-picked words (moon, hello, wind) produced the breakout. **weak** (n=3 episodes). ideas.md should add autocomplete presence to its scoring.

## 3. Description, tags, comments
- **Line 1 (about 120 characters, visible before "more"):** one plain sentence that repeats the search phrase and states the subject, without the answer. Example: "Does running a car heater on full burn more fuel than leaving it off? A side-by-side simulation."
- **Lines 2-4:** the verdict in one sentence (for viewers who tap "more"), then "Sources:" with 1-3 URLs, which are the same sources scripts.md cites.
- **Fixed footer:** "Animation made in code. Narration is AI-generated." Keep it. It is honest and free (section 6).
- **Hashtags:** 2-3 at the end, all directly relevant: one niche tag plus one subject tag, for example #physics #cars or #japanese #learnjapanese. Never trending tags that don't apply.
- **Tags:** 3-6: the search phrase, alternate spellings or romanisations, the named subject. YouTube's search page lists tags among the fields it reads, but no source weighs them. **weak.**
- **Category:** 27 Education for every vertical. It is the channel default for Ten Tongues; Escape Velocity uses 28. **weak** (no evidence that category affects reach).
- **Pinned comment:** the opening question again, plus an invitation to pick a side ("Off or full? Answer before the end."). This is the only place for a comment ask (hooks.md section 6). It needs an owner or API step, at 50 quota units.
- **Related video link:** link each Short to the next Short in the same series. Do not link to old stock-footage long videos. **weak** (no data; the owner still has 123 unlinked Shorts in the to-do).
- **Language:** set the video and audio language to English. For language Shorts, keep the native-language tags already shipped; that experiment, judged 2026-12-02, showed no visible lift.

## 4. Cadence
- **1 Short per day per channel at a fixed hour, at most 2 per day.** Why: Sherman says quality beats quantity and posting time is irrelevant. vidIQ's 10.2 M-channel study found growth rising with frequency, but it combines long and short videos, covers only channels with over 1k subscribers, and is correlational (**weak**). Our network posted 3 Shorts a day per explainer channel and 10-11 a day on Ten Tongues, with medians of 5-24 views (n=63-131 per channel). Volume did not buy reach. **strong** as our own result, but confounded by stock-footage quality.
- **Batch logic:** make a 10-Short batch across at least 3 scene types (animation.md) and at least 3 verticals. Do not ship two Shorts that use the same sim and layout in the same week. This guards against the spam policy's "excessively posted, repetitive" wording, which explicitly allows "a few variations". **weak** (inference from policy).
- **Never delete and re-post a flop.** Fix the next Short instead. **strong** (Sherman).
- **Judge by batch, not by day:** read 10 Shorts at 7 days old before changing one variable (hooks.md section 8).

## 5. Starting reach (what 10k means)
- **Our baseline:** network Short medians are 5-24 views (futurework 7, tradewinds 5, escapevelocity 19.5, tentongues 20; scoreboard 2026-12-02). The best ever is 924. **10k is about 400-2,000x our median.** It is a stretch target for the top 1-in-N Short, not a per-Short expectation. **strong** (n ≈ 340).
- **How reach grows:** a seed test, then expansion on viewer response (section 1). Subscriber count is not a stated gate, and secondary reports say even a channel's first Short can be recommended (SEJ, **weak**). Since 2025-03-31 every replay counts as a view, so loops count (hooks.md).
- **Originality and reach:** YouTube's Creator Liaison said on 2026-10-01 that the recommendation system "will re-evaluate reach" when a channel shifts towards original content. He said "VO descriptions of what's happening on screen, minor technical edits, or template-based bulk changes" do not add enough value. **strong** (Creator Insider, via SEJ). Our code-built simulations with their own argument fit "original". A fixed template with only swapped labels does not.
- **New channel or existing one (recommendation):** launch the master style on **one new channel**. Its history then contains only original animation: YPP review assesses "your channel as a whole" (Help 72851), and the existing channels hold stock-footage backlogs (176 parked and 259 still scheduled, the earliest going public 2026-12-24). Cost: a new OAuth token, phone verification before the first upload (needed for thumbnails; Escape Velocity lesson), and quota shared with the other channels. **weak** (inference). This is the owner's decision.
- **Off-YouTube:** none of this needs Meta. Reels cross-posting stays optional and out of scope.

## 6. Policy risk
| risk | rule (source) | exposure | mitigation |
|---|---|---|---|
| Inauthentic / generic or repetitive (YPP) | template-based content "with little variation"; "too much" of it means the channel can't monetise; no threshold given (YPP policy Help 1311392; 2026-07-16 clarification, TechCrunch) | **high**: one master style, one voice, daily automation | a new sim and argument every Short; rotate scene types and hook types; a narrative arc (hook, run, turn, verdict); no label-swap reuse; keep the scripts.md sourcing |
| Spam: repetitive or excessive posting | "excessively posted, repetitive"; "a few variations" are OK (Help 2801973) | medium | 1-2 per day; no near-duplicates in the same week; never delete and re-post |
| Misleading metadata or thumbnails | spam and deceptive practices policy (Help 2801973) | low | the title, headline and thumbnail show only states that happen in the video (covers.md section 4) |
| AI disclosure | a label is needed for realistic altered or synthetic content. An "AI-generated or altered animation … in a fully animated video" needs none. "Disclosing AI content alone won't limit a video's audience or impact its eligibility to earn money." (Help 14328491) | low | keep `synthetic_media` false (no realistic depiction, no cloned voice). Keep the description footer. If the owner prefers caution, setting it true costs no reach, per YouTube |
| AI persona on sensitive topics | AI personas on finance, legal or medical topics can't monetise (2026-07 clarification) | low | no persona; never do medical or finance advice Shorts |
| Distinct channels | AGENTS.md hard rule (2026 inauthentic rule) | medium | a new voice (voice.md: bf_emma or am_puck), its own palette and schedule |
| Music | one track halves the Creator Pool share (Help 12504220) | none | synthesised SFX only (voice.md) |
| Copied characters or art | originality; no copying of the refs | low | copy the refs' structure only (hooks.md section 3) |

## 7. YouTube Partner Program in Pakistan
- **Standard YPP: available.** Pakistan is on the availability list. **strong** (Help 7101720).
- **Expanded YPP (500-subscriber tier, fan funding only): not available.** Pakistan is absent from its country list. **strong** (Help 13429240). So there are no early Super Thanks or memberships at 500 subscribers.
- **Thresholds:** 1,000 subscribers plus either **10 M qualified Shorts views in 90 days** or 4,000 watch hours in 12 months. **Shorts feed views do not count toward watch hours.** Also required: 2-Step Verification, a linked AdSense for YouTube account, no active strikes, and a human channel review that checks originality. **strong** (Help 72851).
- **Arithmetic:** 10 M in 90 days is about 111k Shorts views per day. At 1 Short a day, that means about 111k per Short, or 11x the 10k target. At the target, YPP through Shorts alone is out of reach. Plan for 2-3 Shorts a day *only if* quality holds, or a long-form path for watch hours. **strong** (arithmetic on official thresholds).
- **Money once in YPP:** Shorts revenue comes from a pooled share, paid on engaged views. Vendor RPM estimates are about $0.03-0.07 per 1,000 views, so 10k views is roughly $0.30-0.70. **weak** (no official RPM).
- **US tax:** Google withholds 0-30% of earnings from US viewers, depending on the treaty claim. With no tax form, the default is 24% of worldwide earnings. Submit the form and any treaty claim by 10 December each year. **strong** (Help 10391362). The Pakistan treaty rate is unconfirmed. This is an owner and tax-adviser item and not urgent before YPP.

## 8. Pass/fail checks (feed rubric.md)
- PASS: the search phrase sits in the first 40 characters and names a concrete subject. FAIL: a clever or abstract title ("The Catch Isn't the Real Test").
- PASS: the core phrase appears in YouTube autocomplete (checked and logged). FAIL: unchecked, or no autocomplete hit and no named subject.
- PASS: the title, frame-0 headline and thumbnail make the same claim and none reveals the answer (languages excepted). FAIL: the answer is in the title, or the title promises a state the video doesn't show.
- PASS: there are no hashtags or emoji in the title, and 2-3 relevant hashtags in the description. FAIL: more than 5 hashtags, a trending tag that doesn't apply, or #shorts in the title.
- PASS: description line 1 has the phrase and the subject, and the sources are listed. FAIL: line 1 is the footer, a link or a subscribe ask.
- PASS: there is no same-sim, same-layout sibling in the last 7 days. FAIL: a label-swap of a recent Short.
- PASS: `BANNED_TITLE` passes, with no medical, finance or income claim. FAIL: any match.

## 9. What to measure (Studio; owner reads)
- **Traffic source per Short:** the search share is the title's own effect. Compare autocomplete-checked titles against unchecked ones on 10 Shorts each.
- **YouTube search terms report** per Short (Studio > Research and traffic source details): feed the real queries back into the next titles.
- **Views at 48 h and 7 days per batch of 10;** median plus hit rate (the share of Shorts over 1k views). The 10k target is judged by the hit rate, not the median.

## Uncertainties
- No YouTube document covers how Shorts rank in search, or how many title characters each surface shows. The 40-character rule is vendor lore.
- Our search-title wins are three to five single videos, confounded by language, word and topic.
- The inauthentic-content rule has no threshold. Whether one fixed visual style counts as a "template" is a judgment by YouTube reviewers that we cannot test in advance.
- I could not read the 2026-10-01 Creator Insider video directly, only SEJ's report of it.
- Whether synthetic TTS narration alone ever needs a label is not answered by YouTube. Its examples cover clones, not generic voices.
- The vendor Shorts RPM figures are rough. The US-Pakistan treaty rate for YouTube income is unverified.
- Whether a new channel or an existing one starts with more reach is not documented. The recommendation above is inference.

Sources: [YouTube Help: how search works](https://support.google.com/youtube/answer/16090438) · [YouTube Help: how recommendations work](https://support.google.com/youtube/answer/16089387) · [YouTube Help: hashtags](https://support.google.com/youtube/answer/6390658) · [YouTube Help: description tips](https://support.google.com/youtube/answer/12948449) · [YouTube Help: spam policy](https://support.google.com/youtube/answer/2801973) · [YouTube Help: YPP policies](https://support.google.com/youtube/answer/1311392) · [YouTube Help: YPP overview & eligibility](https://support.google.com/youtube/answer/72851) · [YouTube Help: YPP availability](https://support.google.com/youtube/answer/7101720) · [YouTube Help: expanded YPP](https://support.google.com/youtube/answer/13429240) · [YouTube Help: altered or synthetic content](https://support.google.com/youtube/answer/14328491) · [YouTube Help: Shorts revenue sharing](https://support.google.com/youtube/answer/12504220) · [YouTube Help: US tax requirements](https://support.google.com/youtube/answer/10391362) · [TechCrunch: Sherman Q&A, 2023](https://techcrunch.com/2023/08/25/youtube-demystifies-the-shorts-algorithm-views-and-answers-other-creator-questions/) · [TechCrunch: AI slop clarification, 2026-07-20](https://techcrunch.com/2026/07/20/youtube-clarifies-policies-around-ai-slop-and-upsetting-videos/) · [Tubefilter: inauthentic content update, 2026-07-13](https://www.tubefilter.com/2026/07/13/youtube-inauthentic-content-monetization-policy-update/) · [SEJ: original Shorts and reach, 2026-10](https://searchenginejournal.com/youtube-original-shorts-reposted-clips-reach/591774/) · [SEJ: Shorts algorithm](https://www.searchenginejournal.com/youtube-shorts-algorithm/543939/) · [YouTube blog: Shorts deep dive](https://blog.youtube/creator-and-artist-stories/youtube-shorts-deep-dive/) · [vidIQ: Shorts titles](https://vidiq.com/blog/post/youtube-shorts-titles/) · [vidIQ: upload frequency study, 2026](https://vidiq.com/research/youtube-upload-frequency-study/) · [vidIQ: Shorts monetization](https://vidiq.com/blog/post/youtube-shorts-monetization/) · [Influencer Marketing Hub: Shorts RPM](https://influencermarketinghub.com/youtube-shorts-rpm/) · [Buffer: Shorts algorithm](https://buffer.com/resources/youtube-shorts-algorithm/) · docs/growth-log.md (round 2b; 2026-11-24 EV Studio read; 2026-12-02 runs) · docs/research/ai-labs-playbook.md (items 4, 13) · channels/escapevelocity/channel.json · channels/tentongues/channel.json · lab/rnd/hooks.md, voice.md, covers.md

COMPLETE
