# scripts.md: the 5 picked Shorts, ready to build

Picks from ideas.md section 3: **S1** closest planet, **L1** tea/chai, **E1** run or walk in rain, **I1** Benford, **B1** zipper merge. Specs come from hooks.md (beats, hook types), voice.md (pace, SFX), covers.md (frame 0, thumbnail), seo.md (title, description) and animation.md (zones, palette, scenes). Evidence labels: **strong** = peer-reviewed paper, official agency or primary dataset; **weak** = magazine, wiki, press or our inference; **[sim]** = a number our own model computes, labelled MODEL on screen and checked by QA against the cited figure.

## 0. Shared rules for all five
- **Format:** 1080x1920, 30 fps, talk mode (voice.md section 2). Voice **bf_emma** at speed 1.0 for the body, 0.94 for the hook, 0.95 for the verdict (new-channel default, voice.md section 4). Native words in L1 use the Ten Tongues voices from `channels/tentongues/channel.json`.
- **TTS text vs screen:** numbers are spelled out in the TTS text ("one point oh four"); the screen shows digits. Synthesise the hook together with the next sentence, then cut at the word timing (voice.md section 3).
- **Times below are targets.** The real clock comes from TTS word timings. Only the Run beat stretches or shrinks (animation.md section 2). Word budget is 80-92 spoken words for 31-34 s (about 165-175 wpm).
- **Every frame:** series chip at y 150-200 (vertical colour); pinned headline at y 288-520; scene at y 560-1240; 2-3-word burned captions at y 1260-1460, with the spoken word in #F0E442; nothing readable at x > 888 or y > 1460. Option A = #E69F00 orange (the "obvious" answer), option B = #56B4E9 blue.
- **SFX** (voice.md section 5): frame-0 tick, counter ticks at most 8/s, a sweep on every ▶▶, a low hit on the Turn, 0.35 s silence before the verdict, a hit on the verdict number. No music.
- **Ending:** a seam loop. The last 15-30 frames tween back to the frame-0 layout and values, and the last spoken line leads back into the opening question. No end card, handle or subscribe ask.
- **Hooks:** each script has 3 hooks. **H1 ships.** H2 and H3 are the A/B arms for hooks.md section 8; swap only the hook audio and the first caption, never the headline.
- **Description template** (seo.md section 3): line 1 = the search phrase plus the subject, no answer; line 2 = the verdict; then `Sources:` with the URLs from the fact table; then the footer "Animation made in code. Narration is AI-generated."; then 2-3 hashtags. Category 27. The pinned comment re-asks the question.
- **Build gates (all five):** the verdict number on screen equals the sim's final counter or the sourced figure; the MODEL label is visible whenever a [sim] number is on screen; the cover frame passes covers.md section 6.

---

## 1. S1: Which planet is closest to Earth? (space, scene A columns, about 32 s)

**Title (33 chars):** Which planet is closest to Earth?
**Headline (pinned, 2 lines):** "Closest to Earth:" / "**Venus** or **Mercury**?", with Venus in orange and Mercury in blue.
**Series chip:** SPACE · MODEL (#22D3EE).

**Hooks**
- **H1 (b, prediction), ships:** "Which planet is closest to Earth? Venus, or Mercury?"
- **H2 (a, who's right):** "Your textbook says Venus. Your calculator says Mercury. Who's right?"
- **H3 (c, contradiction):** "Venus gets closer to Earth than any other planet. So why isn't it our closest?"

**Facts**
| # | claim in the Short | source | label |
|---|---|---|---|
| F1 | Average distance from Earth: Venus 1.14 AU, Mercury 1.04 AU | Stockman, Monroe & Cordner, Physics Today, 2019-03-12, doi 10.1063/PT.6.3.20190312a | weak (magazine commentary, not peer-reviewed), confirmed by our [sim] |
| F2 | The model assumes circular, concentric, coplanar orbits, which is reasonable because the mean eccentricity is 0.06 and the mean inclination 2.6° | same | weak |
| F3 | Mercury is, on average, the closest planet to each of the other seven planets | same | weak |
| F4 | Orbit radii 0.387 AU (Mercury), 0.723 AU (Venus); periods 88.0 d and 224.7 d | NASA Planetary Fact Sheet | strong |
| F5 | Venus is about 0.28 AU away at its closest and 1.72 AU at its farthest (1 ± 0.723, circular model) | arithmetic on F4 | [sim] |

**Sim:** both planets orbit on circles (F4) around a flat Sun disc, with Earth on its 1 AU circle (radius 200 px). Each panel draws an Earth-to-planet line in the option colour and shows two chips: `NOW x.xx AU` and `AVG x.xx AU` (running time-average from t=0). Start state: Venus at inferior conjunction (0.28 AU). Run for **8.0 years = 5 Venus synodic periods** (5 x 583.9 d), so the average closes on a whole number of cycles. QA: the final averages must be within ±0.02 of 1.14 and 1.04; if not, the build fails.

**Layout:** columns variant (animation.md section 3). Left panel VENUS x 48-528, right panel MERCURY x 552-1032, y 560-1240. Sun at each panel's centre (x 288 / 792, y 900), r 28 px #F0E442. Orbits 2 px #2A3850. Chips at panel top-left (x 64 / 568, y 576 and 652). Sim clock in small print at y 524-556: `DAY 0 ▶▶`.

| t (s) | frames | visual | on-screen text | VO (TTS text) | SFX |
|---|---|---|---|---|---|
| 0.0-2.6 | 0-78 | Pre-rolled 0.8 s. Venus near Earth with its short orange line; Mercury mid-orbit with its blue line. NOW chips are live by frame 30 | headline; chips `VENUS · NOW 0.28` and `MERCURY · NOW 0.9x` | "Which planet is closest to Earth? Venus, or Mercury?" | frame-0 tick |
| 2.6-6.0 | 78-180 | Commit: Venus's line is visibly the shortest; its AVG chip pops (0.28) | caption | "Most people say Venus. And right now, it's winning easily." | blip on AVG pop |
| 6.0-11.0 | 180-330 | ▶▶ badge; the sim clock runs at a constant rate set so the AVG cross lands at about 21.5 s (precomputed: the cross day, about day 250, divided by 465 frames, so about 0.54 days per frame). Venus drifts away; Mercury laps Earth | `DAY 80 ▶▶` | "But planets move. Let's run the clock and keep an average." | sweep |
| 11.0-17.0 | 330-510 | Venus heads round toward the far side of the Sun; its line grows long, NOW passes 1.5. The AVG chips climb | `NOW 1.5+` on the Venus chip | "Venus comes close. Then it swings around behind the Sun." | counter ticks |
| 17.0-21.5 | 510-645 | Mercury's line never gets very short and never very long; a min/max bracket draws next to its chip (0.61-1.39) | `0.61 – 1.39` small print | "Mercury never gets that close. But it never gets that far, either." | — |
| 21.5-25.5 | 645-765 | **Turn**: the two AVG chips cross (shown first, 6 px border flash), then ▶▶ to `YEAR 8` | `YEAR 8 ▶▶` | "Now watch the averages. There. They've crossed." | low hit on the cross; sweep |
| 25.5-30.5 | 765-915 | `VerdictCard` across both panels: **Mercury 1.04 AU** vs Venus 1.14 AU, with the number in #F0E442; small print "MODEL: circular, flat orbits · Physics Today 2019" | "On average, Mercury is closest." | [0.35 s silence] "On average, Mercury is closest. One point oh four, against one point one four." | hit on 1.04 |
| 30.5-32.0 | 915-960 | `LoopTween`: the clock rewinds to day 0, Venus slides back to its close pass, chips reset | — | "And it's the closest to every other planet, too." | frame-0 tick at the seam |

Word count: about 86 words.

**Cover frame (frame 0):** the headline; both panels with orbits drawn, Venus's short orange line against Mercury's longer blue one; NOW chips at 0.28 and 0.9x. Venus looks like the winner, and the answer is hidden.
**Thumbnail (2160x3840):** the most divergent state before the turn, at about day 220, with Venus far round its orbit (NOW about 1.6) and Venus's AVG still below Mercury's. Why the cross comes early: averaged over one half of its synodic cycle, Venus's distance already equals its full mean of 1.14, so its running average passes Mercury's about 1.04 before it reaches the far side (our arithmetic; the sim gives the exact day). Headline shortened to "Closest planet to Earth?"
**Description:**
> Which planet is closest to Earth: Venus or Mercury? A simulation of both orbits over 8 years.
> On average Mercury is closer (1.04 AU) than Venus (1.14 AU), and it is the closest planet, on average, to every other planet too.
> Sources: https://physicstoday.aip.org/opinion/venus-is-not-earths-closest-neighbor · https://nssdc.gsfc.nasa.gov/planetary/factsheet/
> Model: circular, flat orbits. Animation made in code. Narration is AI-generated.
> #space #planets #astronomy

**Tags:** which planet is closest to earth, closest planet to earth, mercury, venus, mercury closest planet.
**Pinned comment:** "Venus or Mercury: which did you pick before the averages crossed?"

---

## 2. L1: Tea in different languages: chai or tea? (languages, scene F flat map, about 33 s)

**Title (40 chars):** Tea in different languages: chai or tea?
**Headline (pinned):** "Why **chai** here," / "and **tea** there?", with chai in orange and tea in blue.
**Series chip:** LANGUAGES (#A78BFA).
**Option colours:** A = CHA words (orange, the land route); B = TE words (blue, the Dutch sea route). The twist is that Portugal's sea route is **orange**.

**Hooks**
- **H1 (e, language + why), ships:** "Why is tea 'chai' here... and 'tea' there?"
- **H2 (b, prediction):** "Ten languages. Which ones say chai, and which say tea?"
- **H3 (c, contradiction):** "Portugal got its tea by ship, like the Dutch. So why doesn't it say 'tea'?"

**Facts**
| # | claim in the Short | source | label |
|---|---|---|---|
| F1 | Out of 230 languages sampled, 110 use a word from Sinitic *cha*, 84 one from Min Nan *te*, 36 something else | Dahl, WALS chapter 138 "Tea" (values table) | strong (primary typological dataset) |
| F2 | Countries that got tea overland, in eastern Europe and Asia, use forms like *chai* | WALS ch. 138 | strong |
| F3 | The Dutch bought tea in Amoy (Xiamen), where Min Nan says *te*; their trade spread *te* in Western Europe | WALS ch. 138 | strong |
| F4 | The Portuguese were the first European tea importers (16th century); their route went through Macao, so Portuguese *chá* comes from Cantonese *cha* | WALS ch. 138 | strong |
| F5 | The ten words: Mandarin 茶 chá, Hindi चाय chāy, Urdu چائے chāy, Russian чай chay, Japanese 茶 cha, Portuguese chá; Spanish té, French thé, German Tee, Italian tè | Wiktionary entries 茶, चाय, چائے, чай, chá, té, thé, Tee, tè | weak (wiki); **check each against a dictionary before the build** |

The 6/4 split is our own count of F5, not a WALS figure. Japanese *cha* is a direct Chinese loan, not the overland route, so the map colours Japan orange **without** drawing a route to it.

**Layout:** Equal Earth crop over lon -15° to 150°, lat 0°-65°, fitted to the scene x 48-1032, y 560-1240 (animation.md section 8). Land #2A3850. Two counter chips at top-left: `CHA 0` (x 64, y 576), `TE 0` (x 64, y 652). Word chips sit on each language's country: the native word at 44 px plus the romanisation at 32 px; if a chip would land right of x 888, draw it left with a leader line. China glows #F0E442 at 60%.

| t (s) | frames | visual | on-screen text | VO (TTS text) | SFX |
|---|---|---|---|---|---|
| 0.0-2.8 | 0-84 | Pre-rolled: a dot has already left China on both an orange land path and a blue sea path; both counters at 0 | headline; `CHA 0` `TE 0` | "Why is tea 'chai' here... and 'tea' there?" | tick |
| 2.8-6.0 | 84-180 | Camera eases onto China; the label 茶 pops over it | `茶` | "Both words come from Chinese. The difference is how the tea travelled." | blip |
| 6.0-12.5 | 180-375 | Land route draws west (`evolvePath`, 40 frames) through Central Asia to India, Pakistan and Russia; chips pop: चाय, چائے, чай. Each native word plays in its Ten Tongues voice | `chāy` `chay` | "Over land, it stayed 'cha'. Hindi: [hi: चाय]. Russian: [ru: чай]." | blip per chip |
| 12.5-18.5 | 375-555 | Blue sea route draws from Amoy around Africa to the Netherlands, then fans out over Spain, France, Germany and Italy: té, thé, Tee, tè | `te` chip at Amoy | "But Dutch ships bought tea in Amoy, where people said 'te'. Spanish: [es: té]. German: [de: Tee]." | whoosh on the route |
| 18.5-22.0 | 555-660 | The counters count up to `CHA 110` and `TE 84`, with small print "of 230 languages · WALS" | `CHA 110` `TE 84` | "Out of two hundred thirty languages, a hundred and ten say 'cha'. Eighty-four say 'te'." | ticks |
| 22.0-25.5 | 660-765 | **Turn**: Portugal lights up **orange**, not blue (border flash), and a second sea route, **orange**, draws from Macao to Lisbon | `chá` on Portugal | "Except Portugal. It came by sea... and still says [pt: chá]." | low hit on Portugal |
| 25.5-30.5 | 765-915 | `VerdictCard`: "Land: **cha** · Dutch ships: **te** · Portugal bought in Macao: **chá**". The ten-language strip under it: 6 orange, 4 blue | "Our 10 languages: 6 cha, 4 te" | [0.35 s silence] "Its traders bought tea in Macao, where it was already 'cha'." | hit on Macao |
| 30.5-33.0 | 915-990 | `LoopTween`: routes un-draw back into China, counters reset to 0 | — | "So in your language... is it chai, or tea?" | tick at the seam |

Word count: about 84 English words plus 5 native words (each clip 0.5-0.8 s, cut from Ten Tongues TTS at word timings).

**Cover frame:** the headline; the map with China lit and the two route stubs leaving it (orange west, blue toward the sea); counters at 0. Nothing about Portugal is shown.
**Thumbnail:** the state at 18.5 s (both routes drawn, word chips चाय · чай · té · Tee visible, counters 110/84) with Portugal still grey. Headline "Chai or tea?"
**Description:**
> Tea in different languages: why do some say chai and others say tea? The trade routes on one map.
> Overland trade kept "cha" (chai, chay); Dutch ships from Amoy spread "te". Portugal says "chá" because it bought tea in Macao. WALS counts 110 cha languages, 84 te and 36 other, out of 230.
> Sources: https://wals.info/chapter/138
> Animation made in code. Narration is AI-generated; native words use open TTS voices.
> #languages #etymology #tea

**Tags:** tea in different languages, chai or tea, why is tea called chai, cha vs te, tea etymology.
**Pinned comment:** "What's tea in your language: a cha word or a te word?"

---

## 3. E1: Is it better to run or walk in the rain? (everyday science, scene D stacked, about 32 s)

**Title (39 chars):** Is it better to run or walk in the rain?
**Headline (pinned):** "Rain: **walk** or" / "**run** to stay dry?", with walk in orange and run in blue.
**Series chip:** SCIENCE · MODEL (#F0E442).

**Hooks**
- **H1 (a, who's right), ships:** "You walk. Your friend runs. Who gets wetter?"
- **H2 (b, prediction):** "Caught in the rain. Does running keep you drier?"
- **H3 (d, expectation vs reality):** "Run in the rain and you smash into more drops. So should you just walk?"

**Facts**
| # | claim in the Short | source | label |
|---|---|---|---|
| F1 | In general, running as fast as you can gets you less wet; the exceptions depend on body shape and wind from behind | Bocci, "Whether or not to run in the rain", Eur. J. Phys. 33:1321 (2012), doi 10.1088/0143-0807/33/5/1321; Bocci quoted in NBC News, 2012 | strong (abstract) + weak (press quote for "as fast as you can") |
| F2 | With rain falling straight down, the rain landing on your head adds up with **time** outside, and the rain your front sweeps up adds up with **distance** | the standard model in Bocci 2012 and the textbook treatment; our [sim] implements it | strong (model), [sim] |
| F3 | A 2 mm raindrop falls at about 6.5 m/s | Atlas, Srivastava & Sekhon, Rev. Geophys. 1973 fit to Gunn & Kinzer 1949: v = 9.65 − 10.3·e^(−0.6·D) | strong |
| F4 | The runner sweeps up drops more than twice as fast per second, but finishes about a quarter drier over 100 m | our [sim]: walk 1.5 m/s, run 5 m/s, top area 0.10 m², front area 0.70 m², vertical rain at 6.5 m/s. Walk 43 + 70 = 113 units, run 13 + 70 = 83 units, so 27% fewer; rates 1.70 vs 4.15 units/s (2.4x) | [sim]; the body areas and speeds are our assumptions (weak) |

**QA gate:** the sim's reduction must fall between 20% and 35% and the rate ratio must be at least 2.0; otherwise rewrite the two VO lines that quote them.

**Sim and layout:** stacked panels (animation.md section 3). Panel A WALK (y 560-880) and panel B RUN (y 920-1240). Each panel is a 100 m street, from x 80 (start) to a door at x 860, so 1 m = 7.8 px. One original stick figure per panel, H 240 px: the walker wears an orange cap and the runner a blue scarf (animation.md section 6). Walk cycle 16 frames per step; run cycle 10 frames per step with a 20° forward lean. Rain: vertical streaks 2x18 px #8A97AD at 60%, seeded, about 120 visible per panel, falling at a constant on-screen speed. Drops that hit the figure flash #56B4E9 for 3 frames. Chips at the panel top-left: `WALK · DROPS 0` and `RUN · DROPS 0` (the counter is the model's units, scaled to integers). Sim time runs at **3x** (the badge says `▶▶ ×3`) from t = 3.0 s. At 3x, the runner crosses at 117 px per second (780 px in 6.7 s) and the walker at 35 px per second (22 s), so the camera stays fixed and the gap between them is itself the clock. An 8 px distance bar in the option colour at each panel's bottom edge shows progress to the door.

| t (s) | frames | visual | on-screen text | VO (TTS text) | SFX |
|---|---|---|---|---|---|
| 0.0-2.8 | 0-84 | Pre-rolled: both figures mid-stride under the rain; drops already landing; counters at 1-2 | headline; `WALK · DROPS 2` `RUN · DROPS 2` | "You walk. Your friend runs. Who gets wetter?" | tick plus a quiet rain-noise bed (-30 dB) |
| 2.8-6.5 | 84-195 | Commit: the RUN counter climbs visibly faster; the blue hit-flashes on the runner's front are dense | `▶▶ ×3` | "Running feels worse. You smash into more drops every second." | counter ticks (thinned to 8/s) |
| 6.5-9.7 | 195-291 | The runner's counter runs at more than double the walker's rate; a small rate chip `×2.4` pops beside it | `×2.4 per second` | "Look: the runner's counter climbs more than twice as fast." | blip |
| 9.7-13.5 | 291-405 | **The runner reaches the door** at sim 20 s; the RUN counter freezes at 83 and the panel dims 20%. The walker is at 33 and still a long way from the door | `RUN · 83 · HOME` | "But the runner is already home. The walker is still out there." | door click |
| 13.5-19.3 | 405-579 | Split-up diagram inside the WALK panel: two bars grow, `HEAD` (adds up with time) and `FRONT` (adds up with distance) | `HEAD: time` `FRONT: distance` | "The rain on your head adds up with time. The rain on your front, with distance, and that's the same for both." | — |
| 19.3-22.5 | 579-675 | **Turn**: the WALK counter passes 83 (border flash, shown before it is said) and keeps climbing | `WALK 84 > RUN 83` | "So the walker spends longer under the sky... There. Passed." | low hit at 83 |
| 22.5-25.5 | 675-765 | The walker reaches the door; the counter stops at 113 | `WALK · 113 · HOME` | "And still collecting, all the way to the door." | door click |
| 25.5-30.5 | 765-915 | `VerdictCard`: "**Run: about 27% fewer drops** over 100 m". Small print: "MODEL · straight-down rain · Bocci, Eur. J. Phys. 2012". Second line: "Exception: rain blowing from behind" | verdict | [0.35 s silence] "Running wins: about a quarter fewer drops, in our model. Unless the wind is blowing the rain from behind you." | hit on 27% |
| 30.5-32.0 | 915-960 | `LoopTween`: both figures snap back to mid-stride at the start; counters reset to 2 | — | "So next time... walk, or run?" | tick at the seam |

Word count: about 92 words. If the measured body pace goes above 180 wpm, cut "all the way to the door".

**Cover frame:** the headline; both figures mid-stride in the rain, the runner's front covered in blue flashes; counters both at 2. It reads as "running looks wetter", which is the wrong answer.
**Thumbnail:** the state at about 12 s: the runner is home at 83 and the walker is mid-street at 40, under heavy rain. Headline "Run or walk in rain?" This is a pre-turn state (the walker is still lower).
**Description:**
> Is it better to run or walk in the rain? Two people, the same street, a side-by-side simulation.
> Running gets you wet faster each second, but you are outside for less time. In our model, running over 100 m collects about 27% fewer drops. With wind from behind, a slower speed can be best for some body shapes.
> Sources: https://doi.org/10.1088/0143-0807/33/5/1321 · https://www.nbcnews.com/id/wbna48289836
> Model: straight-down rain at 6.5 m/s, walking 1.5 m/s, running 5 m/s. Animation made in code. Narration is AI-generated.
> #physics #rain #science

**Tags:** run or walk in the rain, is it better to run or walk in the rain, rain physics, walking vs running in rain.
**Pinned comment:** "Walk or run: which did you pick before the walker passed 83?"

---

## 4. I1: Benford's law: which first digit wins? (ideas, scene E graph, about 33 s)

**Title (38 chars):** Benford's law: which first digit wins?
**Headline (pinned):** "Populations: more" / "**1s** or more **9s**?", with 1s in blue and 9s in orange. The "obvious" answer is that the digits come out equal, so the flat 11% line is **orange** (option A) and the bars and the Benford curve are **blue** (option B).
**Series chip:** IDEAS (#CC79A7).

**Hooks**
- **H1 (b, prediction), ships:** "Every country's population. More ones, or more nines?"
- **H2 (a, who's right):** "You say every first digit is equally likely. Your friend says one wins. Who's right?"
- **H3 (c, contradiction):** "Write down any country's population. The first digit is not a coin toss."

**Facts**
| # | claim in the Short | source | label |
|---|---|---|---|
| F1 | Benford's law: the first digit d occurs with share log10(1 + 1/d), so 30.1% for 1 and 4.6% for 9 | Newcomb, Am. J. Math. 1881; Benford, Proc. Am. Philos. Soc. 1938; Berger & Hill survey (arXiv math/0612627) | strong |
| F2 | Country populations follow Benford's law, and steady growth explains why | Sandron, "Do populations conform to the law of anomalous numbers?", *Population* 57 (2002) 753-761 (198 countries, 1997 data) | strong (peer-reviewed); I could not read the full text, so the exact 1997 shares are not quoted |
| F3 | Our data: 237 countries or areas, populations for 2024 | UN DESA, World Population Prospects 2024 (CSV download) | strong (primary dataset) |
| F4 | China, India, the USA, Indonesia and Pakistan start with 1, 1, 3, 2, 2 (about 1.42 bn, 1.45 bn, 345 m, 283 m, 251 m) | WPP 2024 | strong; **recheck at build from the CSV** |
| F5 | Going from 1 million to 2 million needs +100% growth; going from 9 million to 10 million needs +11% | arithmetic | strong |

**Build gate (required; ideas.md flagged it):** compute the first-digit counts from the WPP 2024 CSV (total population, 2024, the 237 locations, excluding regional aggregates). Ship only if the share starting with 1 is within 25-35% and the share starting with 9 is at most 8%. The VO line "the real counts land close to it" ships only if both bins are within ±5 points of Benford. Otherwise swap in reserve B5 (Galton). The on-screen percentages come from the CSV, never from F1.

**Layout:** full graph layout (animation.md section 7). Plot area x 120-888, y 600-1180; 9 bars, each 64 px wide with a 21 px gap, x labels 1-9 at 40 px under y 1180. The y-axis is fixed at 0-35% from the start (no rescale). An orange dashed line at 11.1% (the "equal" guess) with the label `EQUAL? 11%` is drawn in the Hook. Country chips (a name at 32 px on a #151E2E plate) drop from y 600 into their bar. The first 5 drop one at a time; then ▶▶ and the rest fall as dots at 12 per second. Bar 1 and bar 9 carry live percentage chips.

| t (s) | frames | visual | on-screen text | VO (TTS text) | SFX |
|---|---|---|---|---|---|
| 0.0-2.6 | 0-78 | Pre-rolled: the axes are drawn; the orange 11% line is there; China's chip is mid-fall toward bar 1 | headline; `EQUAL? 11%` | "Every country's population. More ones, or more nines?" | tick |
| 2.6-6.0 | 78-180 | Commit: the orange line pulses; a `1 in 9` chip sits on it | `1 in 9 each?` | "Nine possible first digits. So, about one in nine each... right?" | blip |
| 6.0-11.0 | 180-330 | China → 1, India → 1, USA → 3, Indonesia → 2, Pakistan → 2, each chip showing its population | `CHINA 1.42 bn` … | "China: one. India: one. The US: three. Pakistan: two." | blip per drop, pitch by digit |
| 11.0-17.5 | 330-525 | ▶▶: the remaining countries rain in as dots; bar 1 climbs past the orange line; bar 9 barely moves | `237 countries ▶▶` | "Now all two hundred thirty-seven. Watch the ones... and the nines." | sweep, ticks |
| 17.5-22.0 | 525-660 | Bar 1's chip ticks toward ~30%, bar 9's stays near ~5% (values from the CSV); a growth arrow from 1 m to 2 m labelled `+100%` against 9 m to 10 m labelled `+11%` | `1→2 m: +100%` `9→10 m: +11%` | "To go from one million to two, a country has to double. From nine to ten, it grows just eleven percent." | — |
| 22.0-25.5 | 660-765 | **Turn**: the blue Benford curve draws over the bars (`evolvePath`, 30 frames) and lands on top of them (border flash) | `BENFORD'S LAW` | "So countries sit at a one for much longer. That curve is Benford's law." | low hit as the curve lands |
| 25.5-30.5 | 765-915 | `VerdictCard`: "Starts with 1: **{p1}%** · with 9: **{p9}%**" (CSV values) with "Benford: 30.1% · 4.6%" in small print | verdict | [0.35 s silence] "It predicts thirty percent start with one, and under five with nine. The real counts land close to it." | hit on {p1} |
| 30.5-33.0 | 915-990 | `LoopTween`: the dots lift out of the bars back to the top; the bars shrink to 0; China's chip reappears mid-fall | — | "So, pick a country. One, or nine?" | tick at the seam |

Word count: about 92 words (5 of them are the country/digit pairs, which are fast).

**Cover frame:** the headline; the empty bars 1-9 with the orange 11% line and China's chip falling. Nothing about the result is visible.
**Thumbnail:** the state at about 16 s: bar 1 clearly above the orange line, bar 9 short, and no curve yet. Headline "1s or 9s?". This shows real data and leaves the reason (the law) unrevealed. It is the riskiest thumbnail of the five because it shows the direction; if the owner prefers, use the frame at 9 s instead.
**Description:**
> Benford's law with real data: do country populations start with 1 as often as 9? All 237 countries and areas in the UN's 2024 data.
> {p1}% start with 1 and {p9}% start with 9, close to Benford's prediction of 30.1% and 4.6%. Steady growth keeps a population at a leading 1 the longest.
> Sources: https://population.un.org/wpp/ · https://arxiv.org/abs/math/0612627 · https://www.documentation.ird.fr/hor/fdi:010047711
> Animation made in code. Narration is AI-generated.
> #math #benfordslaw #statistics

**Tags:** benford's law, benfords law explained, first digit law, benford's law population.
**Pinned comment:** "Before the curve appeared, did you guess 1 or 'all equal'?"

---

## 5. B1: Zipper merge or early merge? (behaviour, scene B top-down traffic, about 33 s)

**Title (27 chars):** Zipper merge or early merge?
**Headline (pinned):** "Lane closed: merge" / "**early** or at the **end**?", with early in orange and end in blue.
**Series chip:** BEHAVIOUR · MODEL (#009E73).

**Hooks**
- **H1 (a, who's right), ships:** "Lane closed ahead. Merge early, or at the end?"
- **H2 (a, who's right):** "You merge early. The car that drives past you merges at the cones. Who's helping traffic?"
- **H3 (d, expectation vs reality):** "Merging early feels polite. Does it actually shorten the jam?"

**Facts**
| # | claim in the Short | source | label |
|---|---|---|---|
| F1 | In heavy, slow traffic, staying in your lane to the merge point and taking turns reduces "the overall length of traffic backup by as much as 40 percent" | Minnesota DOT, "Zipper merge" page | strong (state agency) |
| F2 | When traffic moves at highway speed with no backup, merging early makes sense | MnDOT, same page | strong |
| F3 | The zipper also reduces speed differences between lanes and "creates a sense of fairness" | MnDOT, same page | strong |
| F4 | Mechanism shown: an early-merge queue stores cars in one lane, so the same number of waiting cars takes more road | our [sim], consistent with F1 | [sim] |

**Sim honesty:** with the same arrivals and the same merge capacity, a queue held in two lanes is about half as long as one in one lane. Real drivers don't all zip, so the zipper panel has **25% of drivers merging early anyway** (seeded), which brings the reduction down into MnDOT's range. **QA gate:** the sim's final backup reduction must be between 30% and 40%. It must never exceed MnDOT's 40%, and the VO quotes MnDOT, not the sim.

**Layout:** stacked panels (animation.md section 3). Panel A EARLY MERGE (y 560-880) and panel B ZIPPER (y 920-1240). Each panel is a two-lane road running left to right, lanes 48 px wide at y centre ±26 px, road #1C2638, dashes #2A3850. The upper lane ends at x 820 with a cone taper (art, may cross x 888). Cars are 44x24 px rounded rectangles in the panel's option colour, with a minimum gap of 6 px. Arrivals: one car every 0.9 s of sim time per panel (identical seeded stream); merge capacity one car every 1.1 s, so a queue builds in both panels. The chip at top-left reads `BACKUP 0 m`, the distance from the cone to the last stopped car, 1 px = 0.6 m. A `MODEL` small-print label sits at the panel's bottom-left. Sim time runs ×4 from t = 6 s.

| t (s) | frames | visual | on-screen text | VO (TTS text) | SFX |
|---|---|---|---|---|---|
| 0.0-2.8 | 0-84 | Pre-rolled: cars already queuing near the cones in both panels; `CLOSED` chip and X on the upper lane | headline; `BACKUP 40 m` both | "Lane closed ahead. Merge early, or at the end?" | tick |
| 2.8-6.0 | 84-180 | Commit: in panel A, cars politely move over early; in panel B, one car drives up the empty lane to the cone (a small vermillion `RUDE?` tag pops over it) | `RUDE?` | "Early feels polite. Driving to the cone feels rude." | blip on the tag |
| 6.0-11.5 | 180-345 | ▶▶ ×4. Panel A: everyone moves over at the `MERGE AHEAD` sign; the upper lane goes empty | `▶▶ ×4` | "Same cars, same closure. Top road: everyone merges early." | sweep |
| 11.5-17.0 | 345-510 | Panel B: both lanes fill to the cone, then cars alternate one by one, with a tiny zipper icon at the cone | `TAKE TURNS` | "Bottom road: both lanes stay full to the cone, then take turns, like a zipper." | soft click per alternate merge, thinned |
| 17.0-21.5 | 510-645 | Panel A's single line stretches left; its upper lane is visibly empty and shaded #F0E442 at 15% | `EMPTY LANE` | "Up top, a whole lane sits empty. So the line has to stretch back." | — |
| 21.5-25.5 | 645-765 | **Turn**: the backup chips diverge (A 300+ m, B ~190 m); a bracket shows the difference (border flash on B) | `BACKUP 310 m` vs `BACKUP 195 m` (sim values) | "The zipper line uses both lanes, so it's much shorter." | low hit |
| 25.5-30.5 | 765-915 | `VerdictCard`: "In heavy traffic: **zipper**. Backups up to **40%** shorter (MnDOT)." Second line, small: "Light traffic? Merge early." | verdict | [0.35 s silence] "Minnesota's transport department says up to forty percent shorter. In light traffic, though, merge early." | hit on 40% |
| 30.5-33.0 | 915-990 | `LoopTween`: queues retract to 40 m; the `CLOSED` chip re-pops | — | "So, next lane closure... early, or the end?" | tick at the seam |

Word count: about 88 words.

**Cover frame:** the headline; both roads with the cones and short queues, both chips at 40 m, the `CLOSED` X visible. The two panels look the same, so the viewer has to guess.
**Thumbnail:** the state at about 15 s: panel A one long line with an empty lane, panel B two full lanes and still growing, chips at about 220 m vs about 150 m. It shows the setup (empty lane vs two lanes) without the final numbers or the verdict. Headline "Merge early or late?"
**Description:**
> Zipper merge or early merge: which is better when a lane is closed? Two identical roads, side by side.
> In heavy, slow traffic, using both lanes to the merge point and taking turns cuts the backup by as much as 40% (Minnesota DOT). When traffic moves at highway speed with no backup, merge early.
> Sources: https://www.dot.state.mn.us/zippermerge/
> Model: same arrivals and merge rate in both roads, 25% of drivers still merge early in the zipper road. Animation made in code. Narration is AI-generated.
> #traffic #driving #zippermerge

**Tags:** zipper merge, zipper merge vs early merge, late merge, lane closed merge, how to merge in traffic.
**Pinned comment:** "Be honest: are you an early merger or a zipper?"

---

## 6. Build and release order
1. **S1 first.** It is scene A, the first scene in animation.md's build order, and its sim is closed-form (no tuning), so it proves the shared components, frame 0, loop seam and render time.
2. **E1**, which adds stick figures (scene D) on the same stacked layout.
3. **I1**, after the WPP gate passes (the data step is cheap; run it before any animation work).
4. **B1** (scene B agents) and **L1** (scene F map plus native-voice clips).
- Release one per day, never two scene types in a row that match (animation.md section 9). Suggested order: S1, L1, E1, B1, I1.
- Before each release: listen through for pronunciation (Mercury, Amoy, Macao, Benford, the native words), run the [auto] checks in animation.md section 10, and log the autocomplete check from ideas.md for the title.

## Uncertainties
- **Timings are paper estimates.** The word counts (84-92) assume about 170 wpm; bf_emma's real pace is unmeasured. If the body runs faster than 180 wpm, cut the marked optional lines rather than speeding up the track.
- **S1** rests on a magazine commentary (Physics Today, 2019) plus our own sim of a circular, flat model. The sim reproduces 1.14/1.04 only if run over whole Venus cycles, which is why the clock stops at 8 years.
- **L1:** the ten native words come from Wiktionary (weak) and still need a dictionary check. The WALS page says "overland" but never "sea route"; "sea" is our reading of the Dutch and Portuguese trade.
- **E1:** the 27% and 2.4x come from our own body areas and speeds, not from Bocci. His paper's general advice (run) is solid; our numbers are an illustration, and the gate allows 20-35%.
- **I1:** the real first-digit shares for WPP 2024 have not been computed yet. The script is written around placeholders {p1} and {p9}, and the "land close" line depends on the gate.
- **B1:** MnDOT's "as much as 40 percent" is a ceiling, not a typical value. The 25% early-merger share in the zipper panel is our assumption, chosen to keep the sim inside that ceiling.
- None of the five has been rendered; the cover frames and Turn moments are untested against "viewed vs swiped".

Sources: [Physics Today: Venus is not Earth's closest neighbor (2019)](https://physicstoday.aip.org/opinion/venus-is-not-earths-closest-neighbor) · [NASA Planetary Fact Sheet](https://nssdc.gsfc.nasa.gov/planetary/factsheet/) · [WALS ch. 138 Tea](https://wals.info/chapter/138) · [Bocci 2012, Eur. J. Phys. (doi)](https://doi.org/10.1088/0143-0807/33/5/1321) · [NBC News on Bocci, 2012](https://www.nbcnews.com/id/wbna48289836) · [ZME Science on Bocci](https://www.zmescience.com/science/physics/better-run-or-walk-in-rain-24072012) · Atlas, Srivastava & Sekhon, Rev. Geophys. 11 (1973) 1-35 · [Thurai et al. on Gunn & Kinzer as the reference](https://par.nsf.gov/servlets/purl/10232030) · [Berger & Hill, Benford's law survey (arXiv)](https://arxiv.org/abs/math/0612627) · [Sandron 2002 (IRD record)](https://www.documentation.ird.fr/hor/fdi:010047711) · [UN WPP 2024 dataset](https://www.un.org/development/desa/pd/node/4327) · [WPP 2024 release note](https://population.un.org/WPP/Publications/Files/WPP2024_Release-Note.pdf) · [MnDOT: zipper merge](https://www.dot.state.mn.us/zippermerge/) · Wiktionary entries for the ten tea words · lab/rnd/hooks.md, voice.md, covers.md, seo.md, animation.md, ideas.md · channels/tentongues/channel.json

COMPLETE
