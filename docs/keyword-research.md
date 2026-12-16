# Keyword research for the daily Shorts (2026-12-15)

Goal: more reach by picking topics people are searching for right now and by putting the words they type into the
title, the first spoken sentence and the caption. Honest metadata only: YouTube's spam policy forbids unrelated
tags and misleading metadata, and Meta limits accounts whose captions carry unrelated hashtags, so a search phrase
is used only when it is genuinely the video's subject.

## Method

- Free, keyless, read-only endpoints, generic User-Agent, a pause between calls, about 225 requests in total:
  - YouTube search autocomplete: `suggestqueries.google.com/complete/search?client=firefox&ds=yt&q=<seed>`
    (13-15 seeds per channel). Run twice: once with no country parameter (results came back partly localised to
    the machine's country: Urdu/Hindi variants, local prices) and once with `gl=us&hl=en`. The US run is the one
    the GitHub workflow will see; the phrases below are taken mainly from it.
  - Google web autocomplete for 2-3 question seeds per channel (`how`, `why`, `what if`, `how many` style).
  - Google Trends daily RSS (`trends.google.com/trending/rss?geo=US`, 10 items on 2026-12-15).
  - Wikipedia most-viewed articles (en, all-access) for 12-14 Dec 2026 (320 unique titles).
- Raw responses stayed in a scratch folder; nothing personal was sent.

### What each source is worth

| Source | Niche fit | Use |
|---|---|---|
| YouTube autocomplete | High. Question-form phrases about evergreen subjects, the exact words typed | Main topic feed |
| Google autocomplete | Medium. More adult/medical/personal-finance noise ("why does my chest hurt") | Secondary, keyword-filtered |
| Google Trends RSS | Very low. 0 of 10 items fit any channel (sports, crime, product recalls, TV) | Only on a niche-keyword hit |
| Wikipedia top pages | Low. About 10 of 320 fit (ChatGPT, Cleopatra, List of countries by GDP, Maillardet's automaton, James Webb...) | Only on a niche-keyword hit |

The two news sources also clash with the explain engine's own rule ("No current news, nothing disputed"), so they
only ever supply a subject that the engine then treats as an evergreen fact topic. Autocomplete does the real work.
One seasonal signal showed up in autocomplete itself: "geminid meteor shower 2026 live" (EV). Sky events and
anniversaries are the kind of "trend" that fits these channels.

## Per-channel findings

### Ten Tongues (tentongues)
Top real phrases (US):
- how to say hello in korean / japanese / chinese / russian / arabic / spanish / german
- how to say hello in different languages; hello in different languages (for kids)
- how to say thank you in japanese / korean / spanish / chinese / vietnamese / russian / arabic
- how to say i love you in spanish / japanese / korean / russian / chinese / french / german
- how to say beautiful in spanish / chinese / french / japanese / korean / russian / arabic / german
- how to say good morning in spanish / japanese / chinese / korean / russian / german / arabic / french
- how to say goodbye in korean / chinese / french / japanese / german
- how to say water in korean / chinese / japanese / arabic / german
- how to say friend in korean / chinese / german / japanese
- how do you say tomorrow in spanish; how do you say mother in spanish

Patterns: "how to say X in <one language>" dominates (one language per search, not "in 5 languages");
"X in different languages"; greetings and feelings outrank nouns. "sign language" is a top completion for
every word (not something we can make).

Topic ideas (single words the chant engine accepts; none are in `lab/chant/used.json` yet):
hello, goodbye, beautiful, sorry, thanks, tomorrow, mother, father, love, family.
("thank you", "good morning", "i love you" are the biggest searches but are two or more words; the chant
engine only takes one word, see Packaging below.)

### Escape Velocity (escapevelocity)
Top real phrases:
- how many earths can fit in the sun / fit inside the sun / can fit in jupiter / in each planet / in a black hole
- why is space black / cold / dark / a vacuum / so cold / cold if the sun is hot / so big / silent
- what if the sun exploded / disappeared / turned into a black hole / went supernova / became a red giant
- what happens if you fall into a black hole / jupiter / saturn / neptune
- planet that rains diamonds / rains glass / looks like earth / orbits a black hole
- why is the moon red / orange / moving away / out during the day
- how big is the universe / the sun / the milky way galaxy
- how far is the moon from earth; how far is the sun from the earth; how far is mars from earth
- james webb space telescope new images; biggest star in the universe; geminid meteor shower 2026

Patterns: "how many earths fit in X", "why is space X", "what if the sun X", "what happens if you fall into X",
"planet that X", "how far is X from earth".

Topic ideas:
1. How many Earths can fit in the Sun?
2. Why is space black if the Sun is so bright?
3. Why is space cold if the Sun is hot?
4. What happens if you fall into Jupiter?
5. The planet that rains glass (HD 189733 b)
6. The planet that rains diamonds (Neptune and Uranus)
7. Why is the Moon moving away from Earth? (3.8 cm a year)
8. What if the Sun turned into a black hole?
9. How far is Mars from Earth? (closest and farthest)
10. Why are the Geminids the best meteor shower? (seasonal, December)

### World in Numbers (worldinnumbers)
Top real phrases:
- how many people live in the world / america / china / india / greenland / new york city
- largest country in the world (by size / by population / in africa / in europe / in each continent)
- smallest country in the world (vatican city, sealand, in asia, in africa, in each continent)
- largest country without snakes
- what percentage of the earth is water; what percentage of the ocean has been explored; what percentage of water is the human body
- how long is the great wall of china; how long is the titanic
- how deep is the ocean / the mariana trench / the titanic
- most populated countries in the world; most populated cities in the world
- richest country in the world; how many countries in the world
- what if everyone on earth jumped at once / slept for 1000 years

Patterns: "how many people live in X", "largest/smallest X in the world", "what percentage of X is Y",
"how deep/long is X", "X in each continent".

Topic ideas:
1. How many people live in Greenland?
2. What percentage of the ocean has been explored?
3. How deep is the Titanic wreck?
4. The largest country without snakes (Ireland, New Zealand)
5. Smallest country in each continent
6. Largest country in each continent
7. How deep is the Mariana Trench vs Mount Everest?
8. What percentage of Earth is water (and how much is fresh)?
9. Most populated city in the world (Tokyo vs Jakarta vs Delhi)
10. What if everyone on Earth jumped at once?

### How It Works Drawn (howitworksdrawn)
Top real phrases:
- how does an engine / automatic transmission / air conditioner / air fryer / alternator / mri / automatic watch work
- how does a heat pump / 3d printer / carburetor / water softener / fridge work
- how does a fridge get cold / make ice / compressor work
- how do planes fly / stay in the air / land / take off / fly upside down
- how does the internet work; how does the heart work
- how does gps work; how does wifi work; how do batteries work; how do microwaves work
- how do they make hot dogs / ramen noodles / gummy bears / almond milk / decaf coffee / chicken nuggets
- how is glass made / blown / transparent / recycled
- how does anesthesia work; how does an iron lung work

Patterns: "how does a/an X work" (by far the biggest), "how do they make X" (food), "how is X made",
"how do planes X".

Topic ideas:
1. How does a fridge get cold?
2. How do planes stay in the air?
3. How does an air conditioner work?
4. How does a heat pump work?
5. How does an automatic watch work without a battery?
6. How is glass transparent?
7. How do they make decaf coffee?
8. How does GPS know where you are?
9. How does an MRI see inside you?
10. How does an air fryer cook without oil?

### Hidden Powers (hiddenpowers)
Top real phrases:
- animal that never dies; animals that never sleep / never stop growing / never forget
- fastest animal in the world / in the ocean / on earth
- animal with the strongest bite force
- how do bats see in the dark / use echolocation / hang upside down / sleep
- how do octopus change color / camouflage / breathe
- can animals sense earthquakes / danger / sadness
- why do cats purr / knead / like catnip / hate water / loaf
- why do dogs wag their tails
- what animal can live the longest / see the most colors / jump the highest
- animals that can camouflage / regenerate / survive without food
- how do bees make honey / communicate; why do animals hibernate / migrate

Patterns: "how do <animal> <ability>", "why do cats/dogs X", "animal that never X", "fastest/strongest X",
"can animals sense X", "what animal can X".

Topic ideas:
1. The animal that never dies (Turritopsis jellyfish)
2. Animals that never sleep (bullfrog claim vs dolphins' half-brain sleep)
3. How do bats see in the dark?
4. How does an octopus change color?
5. Why do cats purr?
6. Can animals sense earthquakes?
7. What animal can see the most colors? (avoid repeating mantis shrimp punch)
8. Fastest animal in the ocean (sailfish)
9. Animal with the strongest bite force (saltwater crocodile)
10. How do bats hang upside down without effort?

### Where It All Began (whereitallbegan)
Top real phrases:
- who invented the wheel / alphabet / internet / zipper / telephone / popsicle / lightbulb
- where does the word soccer / dog / narcissist / testify / algorithm / salary / assassin come from
- why is it called soccer / black friday / history and not herstory / the mandela effect
- when was the first car invented / world cup / iphone made / thanksgiving
- who made the first car / american flag / plane / phone / youtube video
- why do we say bless you after someone sneezes / trick or treat / ow when we get hurt
- origin of christmas / halloween / santa claus
- where did pizza come from

Patterns: "who invented the X", "where does the word X come from", "why is it called X",
"when was the first X", "why do we say X".

Topic ideas:
1. Why is it called soccer?
2. Who invented the popsicle? (an 11-year-old, 1905)
3. Where does the word "assassin" come from?
4. Why do we say "bless you" after a sneeze?
5. Who invented the wheel?
6. Who invented the alphabet?
7. Why is it called Black Friday?
8. Where did pizza come from?
9. Origin of Santa Claus (seasonal, December)
10. Where does the word "narcissist" come from?
Note: religious word origins ("amen", "christ", "allah") appear high but stay off this channel.

### Islam Heritage (islamheritage)
Top real phrases:
- islamic golden age (inventions / science / history / documentary)
- muslim scientists and their inventions; muslim scientists in history
- oldest mosque in the world / in china / india / japan / spain / africa / the philippines
- who was ibn battuta / ibn sina / ibn khaldun / ibn al haytham / ibn rushd
- house of wisdom baghdad; house of wisdom library
- islamic inventions (golden age, in europe, 1001 inventions)
- al andalus history; history of cordoba spain; history of cordoba mosque
- first university in the world (morocco); al khwarizmi algorithm

Excluded by the rules (seen in results, never used): "islamic golden age myth/debunked" (controversy),
"who was ibn taymiyyah / ibn baz / ibn qayyim / ibn arabi / ibn kathir" (theology, sect-adjacent scholars),
lecturer names, Kaaba/Mecca rulings, anything with prophets, companions, hadith, politics or current conflicts.

Topic ideas:
1. Oldest mosque in China (Huaisheng, Guangzhou)
2. Oldest mosque in Japan (Kobe Mosque, 1935)
3. Oldest mosque in Africa
4. Who was Ibn Khaldun?
5. Who was Ibn Rushd (Averroes)?
6. Muslim scientists and their inventions: Al-Jazari's water clocks (avoid the used Elephant Clock angle)
7. How Al-Andalus made Córdoba Europe's biggest city (10th century)
8. Islamic inventions in Europe: the astrolabe
9. Who was Al-Zahrawi, the surgeon of Córdoba?
10. Al-Idrisi's 1154 world map

### AI Shift Today (aishift)
Top real phrases:
- chatgpt vs claude; claude ai vs chatgpt; claude ai tutorial / for beginners / agent
- how to use chatgpt effectively / for beginners / agent / codex / dots
- how to use ai agents; best ai agent; best ai video generator
- ai that can see your screen / control your computer / make videos / edit videos for you
- is ai going to take our jobs / replace programmers / replace doctors
- gemini ai agent / glasses / studio
Patterns: "X vs Y", "how to use X", "ai that can X", "is ai going to X".
Topic ideas: ChatGPT vs Claude (what each is best at); how to use ChatGPT Dots; AI that can see your screen;
how to use AI agents; Gemini AI glasses; Claude for beginners; best free AI video generator; AI that can
control your computer; is AI going to replace programmers (with sourced numbers only); how to use ChatGPT
for studying. Note: the AI Shift engine (`lab/aishift/live.py` on aishift-live) does not read the suggestion
box yet, so this feed is research only for now.

### Leo & Mia, Biscuit & Pepper (leomia, pets)
Wordless cartoons: keywords only, no topic feed. Real phrases: "funny dog cartoon", "cat and dog cartoon",
"funny animal cartoon shorts", "animated short film", "funny cartoon shorts", "cartoons for kids".
Use one of these as the title phrase and 1-2 hashtags (#cartoon #dogcartoon / #catanddog), never more.

## Platform keyword rules (keep it honest)

- Hashtags: at most 3 per Short and all about the subject. YouTube shows only the first three hashtags
  (title, then description) and its spam policy treats unrelated or excessive tags as misleading metadata.
  Meta reduces distribution for captions with unrelated hashtags. No #viral, #fyp, #reels, #trending.
- First second: the search phrase is spoken AND on screen in the first second. The explain engine already makes
  the title "EXACTLY the question beat 1 speaks"; keep it, and keep the searched words in that question.
- Title: the searched words in the order people type them, near the start ("How many Earths fit in the Sun?"),
  then one emoji and one niche hashtag (existing `lab/kit/titles.py` rule).
- Instagram/Facebook: both search captions, not tags. First caption line = the natural search phrase as a plain
  sentence (no emoji soup, no hashtags in the first line), then the question, then max 3 topic hashtags.
- Never chase a trend that is not the video's subject; a trend phrase that does not fit is simply skipped.

## The trend feed (scripts/lab_trends.py)

Daily at 02:30 UTC (`.github/workflows/trends.yml`), before the stock fill and the daily rounds:
1. Autocomplete expansions of per-channel seeds (`trend_seeds` in channel.json overrides the built-in list),
   Google autocomplete, Trends RSS and Wikipedia top pages, all filtered by niche keywords (`trend_keywords`
   overrides) and a junk list (songs, games, local-language tutorials, prices, personal questions, violence).
2. One batched free LunaRoute call per channel (step `lab_trends`, `glm-5.3`, never Anthropic) keeps the phrases
   that fit and rewrites each as a question that keeps the searched words. A pick whose topic shares no content
   word with the searched phrase is dropped in code. If the gateway fails, the keyword filter alone is used.
3. Islam Heritage: politics, sects, rulings, hadith, theology, prophets/companions, modern preachers and current
   conflicts are dropped before and after the model.
4. Dedupe against the suggestion box, the engine's used list (`lab/explain/used_<key>.json` / `lab/chant/used.json`
   on shorts-test, read over HTTPS) and lab Shorts posted in the last 30 days.
5. Writes at most `lab_trends_per_day` (default 3) items per channel into `topic_suggestions_<key>` with
   `platform: "trends"`, `comment` = the searched phrase, `comment_id` = `trend:<hash>`. Unused trend items expire
   after 14 days, and when the box is full old trend items go before viewer comments.

### Will the engines pick them?
- Explain channels (escapevelocity, worldinnumbers, howitworksdrawn, hiddenpowers, whereitallbegan,
  islamheritage): yes. `lab/kit/suggest.py:new_topics` returns every `status == "new"` item regardless of
  platform (newest first, 10 max); `lab/explain/daily.py:627` passes them to `pick_topics`, which offers them to
  the topic model first; facts, the two fact checks and the judge still run; `mark_used` closes the item after a
  passing Short.
- Ten Tongues: yes, but only single words matching `[A-Za-z]{3,9}` (`lab/chant/daily.py:204`). The feed writes the
  bare word ("hello") as topic and the searched phrase as comment.
- AI Shift (aishift-live) and the cartoons (toon-live): no. Their engines do not read the box.
- Caveat: `pick_topics` introduces the list as "Viewers asked for these topics in comments" and trend items are
  newer than most viewer items, so they come first in the 10-item window. See the shorts-test changes below.

## Packaging changes to make

Done on main side (branch `claude/reach-trends`, tested in `tests/test_lab_packaging.py`):
- `pipeline/publish/captions.py`: `plain_title()` strips the trailing hashtag from lab titles, so the Instagram
  caption's first line (`hook_line`) is the plain search phrase. `reels_caption` now uses at most 3 hashtags
  (`REELS_HASHTAGS`): the lab Short's own topic tags first (from `content.tags`, generic ones like #shorts/#viral
  removed, only for `-lab-` rows), then channel.json `hashtags`. Before, most lab channels got no hashtags on
  Instagram (no channel.json `hashtags`) and older channels got 5.
- `scripts/publish_lab_short.py`: `facebook_caption` opens with the plain title (no trailing #tag), uses at most
  3 topic hashtags and no longer pads with the generic `#reels #facts #learn`. The YouTube description's hashtag
  line is `#shorts` plus at most 2 topic tags (`topic_hashtags`), instead of all 3-7 model tags.

Recommended on shorts-test (not changed here):
1. `lab/explain/daily.py:247` (`pick_topics`, the `extra` prompt): split the list into viewer comments and search
   phrases, e.g. "People are searching for these questions right now: [...]. If one fits, keep its searched words
   in the topic." Pass the two groups separately (`suggest.py` can return `platform` with each topic). Today a trend
   item is presented as a viewer request.
2. `lab/explain/daily.py:255`: topics are "a short noun phrase (<= 60 chars)". For an item that came from a search
   phrase, allow the question form as typed (<= 70 chars) so the searched words survive into `write_beats`.
3. `lab/explain/daily.py:398` (`write_beats` prompt): add "If the topic came from a search phrase, beat 1's question
   uses those words in the same order (e.g. 'How many Earths fit in the Sun?')". The title already equals beat 1's
   question, so the phrase then lands in the title, the first spoken second and (with the change above) the
   caption's first line.
4. `lab/explain/daily.py:401`: "hashtags: #shorts plus 3-6 relevant ones" -> "#shorts plus 2 relevant ones (the
   subject and the niche)". Three hashtags in total is all YouTube shows.
5. `lab/chant/daily.py:326` (title prompt): searches are "how to say X in <one language>", not "in 5 languages".
   Put the most-searched language of the five in the title: "How to say HELLO in Japanese (+4 more)? 👋 #languages".
   Search order from autocomplete: Korean, Japanese, Chinese, Spanish, French, German, Russian, Arabic.
   `lab/chant/daily.py:329`: "hashtags: 3-8" -> "3, including #shorts".
6. `lab/chant/daily.py:204`: allow multi-word phrases up to 2-3 words ("thank you", "good morning", "i love you"),
   the three biggest searches in the niche; the feed would then pass them through (today it only writes one-word
   topics because the engine rejects the rest).
7. `lab/kit/suggest.py:59`: return viewer comments before trend items (or interleave) so the 3 daily trend items
   never crowd viewer ideas out of the 10-item window.

## Status (2026-12-15, WIP)
Done: research above, `scripts/lab_trends.py`, `.github/workflows/trends.yml`, main-side packaging changes, tests
(`tests/test_lab_trends.py`, `tests/test_lab_packaging.py`, both passing; `tests/test_captions.py` still passes).
Left: owner turns it on (setting `lab_trends_enabled` = true; optional `lab_trends_per_day`); first run as
`gh workflow run trends.yml -f dry_run=true` to review picks; shorts-test prompt changes listed above; merge to main
only after review.
