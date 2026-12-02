# voice.md: pace, talk vs watch-only, sound design, Kokoro voices

Scope: the master 25-40 s 2D-animated Short (structure and hook spec in hooks.md). Evidence labels as in hooks.md: **strong** = YouTube primary source, a model's own licence/docs, peer-reviewed study, or our own data with n >= 30; **weak** = vendor/creator claims, single cases, our inference. YouTube publishes no figures on Shorts pace, sound-on share or voice choice, so every number below that is not ours or a licence fact is weak.

## 1. What is known
- **Refs (owner, observed):** 5 of 8 are watch-only or mostly so (c1 talks 18 words then goes silent; c2, c4, c5 never talk; c7 swaps words then a song). The 3 talking ones run 177-182 wpm with 2-3-word burned captions, the spoken word highlighted (c3). **weak** (n=8, chosen by taste, view counts unknown).
- **Our data, pace:** the channels whose Shorts hold 40-75% speak at or below 1.0x (tradewinds bm_george +0%, tentongues af_bella -4%); the two sped-up channels (futurework +4%, escapevelocity +2%) hold 38%. Correlation across 4 channels, confounded by niche. **weak.** The escapevelocity hook-pace A/B (hook -6%, body +2%, from 2026-12-01) is unread because the pipeline was paused on 2026-12-02. [growth-log Q2/Q3, 2026-11-24; 2026-12-02]
- **Our data, audio as content:** the network's best Shorts are Ten Tongues pronunciation Shorts ("Moon in Japanese" 865 views at 2 d, "Rice in Russian" 924). There the voice *is* the payoff, so a watch-only version cannot exist for language Shorts. **strong** for that format (n=131 Shorts), untested for explainers.
- **Lecture-video pace:** in 6.9 M edX sessions, faster speakers held viewers longer (the most engaging spoke ~254 wpm; under ~166 wpm did worst). Lectures, not a feed, and with a human speaker's enthusiasm. **strong study, weak transfer.** [Guo, Kim & Rubin, L@S 2014]
- **Sound-off share:** no YouTube figure exists for Shorts. The only YouTube claim (2016, all YouTube, a Google agency lead) is 96% sound-on; the often-quoted "85% silent" is 2016 Facebook. **weak/outdated.** Rule stays as in hooks.md: the Short must work muted.
- **Disclosure:** YouTube requires the AI label for *realistic* altered/synthetic content; its voice examples are cloning a real person's voice (needs a label) and cloning your own (does not). A generic TTS narrator over obviously animated graphics is not a realistic depiction. **strong** (Help 14328491). Matches AGENTS.md (`synthetic_media` false). Keep "Narration is AI-generated" in the description. It is honest and free. A third-party source claims the label itself has no reach cost; YouTube has not said so (**weak**).
- **Monetisation policy:** "inauthentic content" (renamed July 2025, clarified 2026-07-16) demonetises generic, template-based videos with little variation; a cited example is slideshow channels with the same narration on every upload. TTS itself is not named as a problem. **strong** (YPP policy page; TechCrunch 2026-07-20 reporting YouTube). Risk for us: the *same* voice reading the *same* script shape every day. Mitigation in section 4.
- **Music costs money on Shorts:** a Short with one music track sends half of its engaged-view revenue to music partners instead of the Creator Pool (two tracks: two thirds). Shorts can't use Creator Music. **strong** (Help 12504220, 11611019). Code-synthesised sound effects are not music tracks and have no licence question (pipeline/sfx.py today).
- **Kokoro licence:** Kokoro-82M weights are Apache-2.0; the model card says commercial deployment is welcome. Training data is described as public domain, permissive (Apache/MIT, CC BY: Koniwa, SIWIS) and *synthetic audio from closed commercial TTS providers*; no custom voice clones. **strong** (model card). Residual risk: those providers' terms on training use are not ours to verify, and no Kokoro voice imitates a named person. **weak** risk, accepted already for all channels.

## 2. Talk vs watch-only (decision)
Default for the master style: **talk mode**, with a watch-only variant reserved for a test.
- Why talk: our only Shorts that pull views carry spoken payoffs; search-shaped titles need a spoken, captioned subject; narration lets a 30 s sim carry a number-led argument. Watch-only works in the refs because the scene alone explains a simple contrast (c2, c4, c5); many of our ideas need one spoken sentence of setup. **weak** (inference).
- Watch-only is allowed when the whole idea fits in on-screen labels of ≤ 9 words every 3-4 s (hooks.md section 5) and the twist is visual (a counter flip). Then use sound design only (section 5), never music.
- Hybrid (c1 shape): speak the hook and the verdict only (≈ 25-35 words total), watch-only in between. This is the cheapest A/B arm: same render, different audio track.
- Test: 10 talk vs 10 hybrid on matched idea types; compare "viewed vs swiped" and average % viewed in Studio. No ranking before n ≥ 10 each.

## 3. Pace spec (talk mode)
| part | rate | words | notes |
|---|---|---|---|
| Hook (0-2.5 s) | Kokoro `speed` ≈ 0.94 (EV `hook_rate` -6%) | 6-12 | starts ≤ 0.2 s; question or setup ending on it |
| Body | `speed` 1.0 | 160-180 wpm effective | one idea per sentence, 5-14 words; name or number last |
| Pre-verdict | 0.3-0.4 s silence | — | the only planned silence; the counter keeps moving (hooks.md: no 1 s stillness) |
| Verdict | `speed` ≈ 0.95 | 6-12 | the number spoken after it is shown |
- Budget: 30 s ≈ 75-90 spoken words; 25 s ≈ 65-75; 40 s ≈ 105-115. This matches the shipped Shorts word targets (75-110) and the refs' 177-182 wpm. **weak.**
- Measure, don't guess: Kokoro's natural wpm differs per voice. Compute wpm from the TTS word timings the pipeline already writes for captions (`render.write_ass`); QA rejects a body outside 150-190 wpm or any internal pause > 0.6 s outside the pre-verdict gap.
- Short inputs (< 10-20 tokens) degrade Kokoro output; ≥ 400 tokens sounds rushed (model docs, **strong**). Synthesise the hook together with the next sentence, then cut at the word timing; never synthesise a 3-word line alone.
- Don't speed whole tracks above +4% to fit length; cut words instead (our +rate channels retain worst, **weak**).
- Pronunciation: numbers as words in the TTS text ("forty-two millilitres"), digits on screen. Hand-check names (spacecraft, places) with a per-channel lexicon; misaki mispronunciations are a fail in rubric.md.

## 4. Kokoro voices to test (all Apache-2.0, all already installable on runners)
Grades are the model author's own (overall, from VOICES.md): quality of training data, not listener tests. **strong** as the author's grade, **weak** as a prediction of retention.

| voice | grade | why test | conflict |
|---|---|---|---|
| af_heart | A | best-graded; warm, clear | used by Escape Velocity |
| af_bella | A- | 10-100 h of training data; energetic | used by Ten Tongues |
| bf_emma | B- | best British female; unused in network | none |
| af_nicole | B- | headphone/soft trait: test only for calm "watch" topics | none |
| am_puck | C+ | most lively male; unused | none |
| am_fenrir | C+ | deeper male | used by film recaps |
| am_michael | C+ | steady male | used by Future Work |

- Pick rule: if the restart *replaces* an existing channel, keep that channel's voice (identity, inauthentic-content distinctness). If it is a new channel, start with **bf_emma** and **am_puck** (unused, so no cross-channel sameness), with af_heart as the quality ceiling control.
- Blends: Kokoro can average two voice tensors (e.g. 70% bf_emma + 30% af_heart) to make a voice no other channel has. Verify the call in the installed kokoro version before relying on it. **weak.**
- Listening test protocol (blind, owner + 1 other): the same 85-word script rendered by each shortlisted voice at speed 1.0, file names randomised; score clarity, energy, "sounds like a person explaining", mispronunciations; then one live A/B of the top two on 10 Shorts each.
- Variation against "template" risk: one fixed voice per channel (identity) but vary sentence shapes, hook types (a)-(e) and scene types across days; never reuse a script skeleton word-for-word. **weak** (inference from the policy wording).
- Non-English lines (language ideas): keep the configured Ten Tongues voices, already licence-checked (Kokoro + Piper CC0/permissive voices; Korean, Arabic, Indonesian deferred). ff_siwis (B-) and jf_alpha (C+) are the best-graded non-English Kokoro voices.

## 5. Sound design (code-synthesised only, no music)
Everything below is generated in Python/ffmpeg (extend pipeline/sfx.py), so there is no licence or Content ID question and no music revenue split. Levels are relative to the voice. **weak** (craft defaults, no study).
| event | sound | length | level |
|---|---|---|---|
| frame 0 | soft "start" tick or the sim's own sound already running | 40-80 ms | -18 dB |
| scene cut / panel swap | filtered-noise whoosh | 120-200 ms, peaks on the cut frame | -17 dB (current default) |
| counter tick | sine click 2-3 kHz | 15-25 ms, max 8 per second (thin out faster counters) | -24 dB |
| label pop-in | pitched blip, pitch rises with value | 50 ms | -20 dB |
| speed-up badge "▶▶" | rising sweep | 0.4-0.6 s | -20 dB |
| turn (counter flips) | low hit 60-90 Hz + click | 250 ms | -14 dB |
| verdict | silence 0.3-0.4 s before, then hit on the number | — | -14 dB |
| loop seam | the frame-0 sound, so the replay sounds continuous | as frame 0 | as frame 0 |
- Watch-only Shorts: add a quiet synthesised bed (two detuned sine/triangle notes, slow 4-8 s swell, -28 dB) so the feed never plays silence; still not a music track in the licensing sense, but keep it non-melodic so it cannot resemble a song. **weak.**
- Mix: voice peaks around -1 dBTP after a limiter; aim near -14 LUFS integrated (common loudness normalisation target reported for YouTube; YouTube does not document it, **weak**). Keep amix normalize=0 (shipped fix).
- Duck SFX 6 dB under speech; never put a whoosh on a spoken key number.
- Never: trending songs, recognisable melodies, the refs' song (c7), Audio Library tracks baked into the file (revenue split + claim risk), voice clones of real people.

## 6. Pass/fail checks (feed rubric.md)
- PASS: speech starts ≤ 0.2 s; body 150-190 wpm measured from word timings. FAIL: lead-in silence > 0.3 s, or +rate track stretching above +4%.
- PASS: every number and name pronounced correctly on listen-through. FAIL: a misread unit, name or digit.
- PASS: muted playback still tells the whole question and verdict through on-screen text. FAIL: the verdict exists only in audio.
- PASS: only synthesised SFX, no music track. FAIL: any song, melody or library track.
- PASS: loop seam audio is continuous (no click, no cut word). FAIL: audible pop or a word cut at the seam.
- PASS: voice matches the channel's fixed voice. FAIL: a voice already used by another network channel on a new channel.

## Uncertainties
- No official data on Shorts pace, sound-on share or voice effects; pace targets rest on 8 refs, a lecture study and a confounded 4-channel correlation.
- Kokoro grades rate training data, not listener preference; no blind test of these voices exists online.
- Kokoro's training includes audio from commercial TTS providers whose terms we cannot check.
- The 2026 template policy has no YouTube example about one TTS voice used daily; our mitigation is inference.
- The escapevelocity hook-pace A/B is unread because of the pause.
- Talk vs hybrid is untested on animated explainers.

Sources: [YouTube Help: disclosing altered or synthetic content](https://support.google.com/youtube/answer/14328491) · [YouTube blog: disclosing AI content](https://blog.youtube/news-and-events/disclosing-ai-generated-content) · [YouTube Help: YPP policies](https://support.google.com/youtube/answer/1311392) · [TechCrunch: inauthentic-content clarification, 2026-07-20](https://techcrunch.com/2026/07/20/youtube-clarifies-policies-around-ai-slop-and-upsetting-videos/) · [Social Media Today: repetitious → inauthentic](https://www.socialmediatoday.com/news/youtube-clarifies-monetization-update-inauthentic-repeated-content/752892/) · [YouTube Help: Shorts revenue sharing](https://support.google.com/youtube/answer/12504220) · [YouTube Help: Creator Music](https://support.google.com/youtube/answer/11611019) · [YouTube Help: Audio Library](https://support.google.com/youtube/answer/3376882) · [YouTube Help: Shorts music eligibility](https://support.google.com/youtube/answer/13486873) · [Kokoro-82M model card](https://huggingface.co/hexgrad/Kokoro-82M) · [Kokoro VOICES.md](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md) · [Guo, Kim & Rubin, L@S 2014](https://www.cs.rochester.edu/hci/pubs/pdfs/edX-MOOC-video-production-and-engagement_LAS-2014.pdf) · [MIT News on Guo 2014](https://news.mit.edu/2014/what-69-million-clicks-tell-us-about-how-fix-online-education) · [Nieman Lab: YouTube 96% sound on, 2016](https://www.niemanlab.org/reading/youtube-takes-a-shot-at-facebook-our-audience-continues-to-watch-not-scroll-with-sound-on/) · [Digiday: silent Facebook video, 2016](https://digiday.com/media/silent-world-facebook-video/) · docs/growth-log.md (2026-11-24 Q2/Q3, 2026-12-02) · lab/refs/

COMPLETE
