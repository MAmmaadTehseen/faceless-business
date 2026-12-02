# ideas.md: 30 Short ideas, scored, best 5 picked

Scope: ideas for the master 25-40 s Short (hooks.md, voice.md, covers.md, seo.md, animation.md). The five verticals are space, languages, everyday science, ideas and behaviour. Everything is 2D code animation: no 3D, no stock clips, and no copied characters, songs or videos.

Evidence labels follow hooks.md:
- **strong**: a peer-reviewed paper, an official agency page (NASA, a state DOT, US DOE), a university physics demo page, or a primary dataset.
- **weak**: a press summary, an encyclopaedia or wiki, or our own inference.
- **[sim]**: our animation computes the shown number from the source's model. The label says "MODEL", and QA checks the number against the cited figure (animation.md section 0).

## 1. Scoring (max 12)
**Hard gates.** An idea is out if it fails any of these:
- The answer is TRUE and has at least one strong source.
- It makes no medical, finance or income claim (`BANNED_TITLE`).
- It does not reuse a ref's structure: forest fire, Jevons fence, car heater, Hofstadter mower, sunflowers, Braess, keep-off-the-grass norms or the Punjabi song.

| key | criterion | points |
|---|---|---|
| G | **Gap**: there are two plausible answers, and most viewers commit to the wrong one (hooks.md section 2) | 0-3 |
| V | **Visual proof**: the animation shows the answer before the voice says it (the Turn beat) | 0-3 |
| D | **Demand**: YouTube autocomplete (`suggestqueries`, ds=yt), checked 2026-12-03. 2 = the core phrase returns 2+ related suggestions; 1 = only the exact phrase comes back, or demand exists only for a nearby phrase; 0 = no suggestions | 0-2 |
| S | **Source**: 2 = a strong source states the number or claim; 1 = the claim is strong but its detail rests on a weak source | 0-2 |
| B | **Build**: 2 = an existing animation.md scene with no new logic; 1 = new sim logic on an existing scene | 0-2 |
| P | **Saturation**: -1 if a large explainer channel shows up in the autocomplete (Veritasium, Vsauce, Numberphile) | -1-0 |

The weights are **weak**: we chose them and have not tested them. D carries the same weight as S because our own data shows that named, search-shaped titles win the first day (growth log 2026-12-02: "Moon in Japanese" reached 865 views at 2 days; the Future Work "logins" Shorts got 111-115 views against 44-45 for their siblings).

## 2. The 30 ideas

### Space
| # | question (hook) | surprising TRUE answer | sources | scene | G V D S B P | total |
|---|---|---|---|---|---|---|
| S1 | Which planet is closest to Earth? | **Mercury**, on average: about 1.04 AU vs 1.14 AU for Venus. Venus is closest only at its nearest pass, then it swings behind the Sun. On average Mercury is the closest planet to every planet. | Stockman, Monroe & Cordner, Physics Today 2019-03-12; Wolfram Demonstrations (1.0378 vs 1.1357 AU) [sim] | A columns | 3 3 2 2 1 0 | **11** |
| S2 | Which takes more energy to reach: the Sun or Mars? | **The Sun, at 55 times** the launch energy of Mars. Earth's sideways orbital speed has to be cancelled. | NASA, "It's surprisingly hard to go to the Sun" (2018) | A | 3 2 1 2 1 0 | 9 |
| S3 | A ship is ahead of you in the same orbit. Do you speed up or slow down to catch it? | **Slow down.** Thrusting forward raises your orbit and you fall behind. Braking drops you lower, where you move faster. | JPL Basics of Space Flight; NASA Gemini IV history (first rendezvous attempt failed) | A columns | 3 3 0 2 1 0 | 9 |
| S4 | On Venus, which is longer: a day or a year? | **The day.** One spin takes 243 Earth days and one orbit takes 225. | NASA Venus facts | F orbit variant | 2 2 1 2 2 0 | 9 |
| S5 | What colour is a sunset on Mars? | **Blue.** Fine dust scatters blue light forward, close to the Sun's direction. | NASA/JPL Curiosity release, 2015 | A | 2 2 2 2 1 0 | 9 |
| S6 | Is there gravity on the ISS? | **About 90%** of the gravity on the ground. Astronauts float because they are falling around Earth. | NASA | C | 2 3 0 2 1 0 | 8 |

### Languages
| # | question (hook) | surprising TRUE answer | sources | scene | G V D S B P | total |
|---|---|---|---|---|---|---|
| L1 | Why do some languages say "tea" and others "chai"? | The word travelled two ways. **Overland** it stayed *cha* (chai, chay). Dutch ships carried Min Nan *te*. Out of 230 languages, 110 use cha, 84 use te and 36 use another word. **Twist:** Portugal traded by sea but says *chá*, because it bought tea through Macau (Cantonese *cha*). | Dahl, WALS chapter 138 "Tea" | F map | 2 3 2 2 2 0 | **11** |
| L2 | How do you say "bread" in Japanese? | **パン (pan)**, from Portuguese *pão*, borrowed after contact began in 1543. | Wiktionary パン; Language Log (weak); contact date strong | F + D word card | 2 2 2 1 2 0 | 9 |
| L3 | Which language is spoken fastest? | Japanese has about 50% more syllables per second than Vietnamese or Thai, **yet all 17 languages studied carry about 39 bits per second**. | Coupé et al., Science Advances 2019 | A | 3 2 2 2 1 0 | 10 |
| L4 | Is there one word every language shares? | **"Huh?"** Its form and job are far more alike than chance across 31 languages (10 studied in detail). | Dingemanse, Torreira & Enfield, PLOS ONE 2013 | D dialogue | 3 2 1 2 1 0 | 9 |
| L5 | Is light blue a separate colour in Russian? | **Yes.** Goluboy and siniy are two basic colours. Russian speakers told two blues apart faster when the pair crossed that line, and the advantage vanished under verbal load. | Winawer et al., PNAS 2007 (replication mixed) | C | 2 2 1 2 2 0 | 9 |
| L6 | Why is pineapple "ananas" in almost every language? | It comes from the Tupi word *nanas*. In English, "pineapple" first meant a pine cone. | Etymonline; Dictionary.com (weak on Tupi) | F | 2 2 2 1 2 0 | 9 |

### Everyday science
| # | question (hook) | surprising TRUE answer | sources | scene | G V D S B P | total |
|---|---|---|---|---|---|---|
| E1 | Caught in the rain: should you run or walk to stay drier? | **Run.** The rain on your head adds up with time, and the rain on your front adds up with distance, so going faster cuts the total. The exception is a tailwind with a thin body. | Bocci, Eur. J. Phys. 33:1321 (2012) [sim] | D stacked | 3 3 2 2 1 0 | **11** |
| E2 | Milk in your coffee now or later, to cool it fastest? | **It depends on the milk.** Fridge-cold milk cools more if you add it later. Room-temperature milk makes no difference under Newton's law. | Memorial Univ. coffee-cooling notes; Duke QR exercise (weak) | A | 2 2 0 1 2 0 | 7 |
| E3 | A metal block and a plastic block: which melts an ice cube faster? | **Metal**, even though it feels colder. Both are at room temperature, and metal conducts heat into the ice faster. | Purdue demo 3B-05; UCSB lecture demo 52.10 [sim] | C | 3 3 2 1 1 0 | 10 |
| E4 | Does hot water freeze faster than cold? | **Not reliably.** A controlled study found no real effect, although the claim is still disputed. | Burridge & Linden, Sci. Rep. 2016; Chemistry World | A | 2 1 2 2 1 -1 | 7 |
| E5 | Does a fan cool a room? | **No.** It warms the room slightly. It cools *you* through wind chill, so switch it off when you leave. | US DOE Energy Saver (archived "fans cool people, not rooms") | A | 2 2 2 2 2 0 | 10 |
| E6 | Why do lakes freeze from the top down? | Water is **densest at about 4 °C**, so the coldest water floats. | USGS Water Science School | C | 1 2 1 2 2 0 | 8 |

### Ideas
| # | question (hook) | surprising TRUE answer | sources | scene | G V D S B P | total |
|---|---|---|---|---|---|---|
| I1 | Take every country's population. Does it start with 1 as often as with 9? | **No. A leading 1 comes about 6x as often** (Benford's law predicts 30.1% vs 4.6%). | Newcomb 1881; Benford 1938; Sandron, Population 2002; data: UN World Population Prospects [sim from data] | E | 3 2 2 2 2 0 | **11** |
| I2 | Three doors on a game show. Stick or switch? | **Switch**: it wins 2 times in 3. | Selvin, The American Statistician 1975 [sim] | D | 3 3 2 2 1 -1 | 10 |
| I3 | How many people do you need for a 50/50 chance of a shared birthday? | **23.** | standard probability [sim] | E | 2 3 2 2 2 -1 | 10 |
| I4 | Bombers come back full of holes. Where do you add armour? | **Where there are no holes**: the planes hit there never came back (Wald, 1943). | Mangel & Samaniego, JASA 1984 | C | 2 3 2 2 2 -1 | 10 |
| I5 | A university admits more men than women. Is it biased against women? | **Department by department, the bias slightly favoured women.** Women had applied to the harder departments (Berkeley, 1973). | Bickel, Hammel & O'Connell, Science 1975 | E | 3 2 2 2 1 0 | 10 |
| I6 | Do your friends have more friends than you? | **Yes, for most people**, because popular people appear on many friend lists. | Feld, American Journal of Sociology 1991 [sim] | B network | 3 2 1 2 1 0 | 9 |

### Behaviour
| # | question (hook) | surprising TRUE answer | sources | scene | G V D S B P | total |
|---|---|---|---|---|---|---|
| B1 | Lane closed ahead: merge early, or at the very end? | **In heavy traffic, at the end, taking turns.** The backup gets up to 40% shorter. (In light traffic, merge early.) | Minnesota DOT zipper-merge page and work-zone sheet ("up to 50%, 40% common") [sim, tuned and labelled] | B two lanes | 3 3 2 2 1 0 | **11** |
| B2 | A fight starts on a busy street. With more people watching, is there more help or less? | **More.** In 219 CCTV-recorded conflicts in the UK, the Netherlands and South Africa, someone helped in 9 out of 10. | Philpot et al., American Psychologist 2020 | C + D (no violence shown) | 3 2 2 2 1 0 | 10 |
| B3 | 22 cars drive on a ring road with no accident and no exit. Can a jam appear? | **Yes, within minutes.** One small brake grows into a wave that moves backwards. | Sugiyama et al., New J. Phys. 2008 [sim] | B ring | 2 3 2 2 1 0 | 10 |
| B4 | A crowd at a narrow exit: rush or walk? | **Rushing slows the flow.** In models, a pillar in front of the exit can even raise it. | Helbing, Farkas & Vicsek, Nature 2000 [sim] | B | 3 3 1 2 1 0 | 10 |
| B5 | 787 people guess an ox's weight. How close is the middle guess? | **Within about 1%**: 1,208 lb against 1,197 lb. Galton printed 1,207 vs 1,198, and Wallis corrected it in 2014. | Galton, Nature 1907; Wallis, Statistical Science 2014 | E | 2 3 2 2 2 0 | **11** |
| B6 | If everyone only wants 1 neighbour in 3 to be like them, what happens? | **Near-total separation** emerges from that mild preference. | Schelling, J. Math. Sociology 1971 [sim] | A grid | 3 3 1 2 2 0 | **11** |

Demand evidence, all from YouTube autocomplete on 2026-12-03 ("0" means no suggestions came back):
- **D2:** "which planet is closest to earth" (6 suggestions); "tea in different languages" and "how to say tea…"; "is it better to run or walk in the rain"; "benford's law" (10); "zipper merge" (10, including "zipper merge vs early merge"); "fastest spoken languages"; "bread in japanese" (8); "pineapple in different languages" (6); "ice melting blocks"; "does a fan cool a room"; "mpemba effect" (Veritasium appears); "bystander effect" (10); "phantom traffic jam" (9); "wisdom of the crowd"; "monty hall problem"; "birthday paradox" (Vsauce and Numberphile appear); "survivorship bias"; "simpson's paradox"; "sunset on mars" ("…is blue").
- **D1:** "huh in different languages", "crowd evacuation simulation", "schelling segregation model", "friendship paradox", "why is venus day longer than year", "parker solar probe" (topic only), "why do lakes freeze from top to bottom", and "blue in russian" (those suggestions are about other things).
- **D0:** "why is tea called chai", "orbital mechanics slow down", "milk in coffee cool faster", "newton's law of cooling coffee", "arigato portuguese", "escalator stand or walk".

## 3. The best 5
The seven ideas scoring 11 are S1, L1, E1, I1, B1, B5 and B6. Tie-break rules: one idea per vertical, five different scene types, at least three hook types (hooks.md section 4), and no sensitive framing.
- B5 drops out because it would repeat scene E alongside I1.
- B6 drops out because a segregation sim invites a racial reading that the Short cannot handle in 30 s, and it would repeat scene A alongside S1.
- B1 sits on the line between behaviour and everyday science. It is driver behaviour (politeness against throughput), so it fills behaviour. Its scene B is top-down 2D with lane merging, not the Braess network of ref c6.

| pick | vertical | scene (animation.md) | hook type | frame 0 (cover) | Turn (shown before said) | verdict line | title (search phrase, at most 40 chars) |
|---|---|---|---|---|---|---|---|
| **S1** | space | A columns: left panel VENUS (orange #E69F00, the obvious answer), right panel MERCURY (blue #56B4E9). In each, the Sun at the centre, Earth and the planet on flat circular orbits, and a live Earth-planet line with an "AVG DISTANCE" counter | (b) prediction | "Which planet is closest to Earth?" Venus is near its closest pass (0.28 AU, so it is visibly winning) | ▶▶ 10 YEARS: Venus swings behind the Sun (1.72 AU), and the running averages cross. Mercury's settles lower | "On average, Mercury is closest: 1.04 vs 1.14 AU." [sim; label MODEL: circular, flat orbits] | Which planet is closest to Earth? |
| **L1** | languages | F flat map: China lit; an orange land route (CHA) and a blue sea route (TE); a counter chip for each | (e) language, plus a why | "Why 'chai' here and 'tea' there?" Both routes leave China; the counters read CHA 0, TE 0 | The counters climb to 110 and 84. Portugal, a sea trader, lights up **orange**, and a Macau label pops | "Land said cha, sea said te. Portugal bought in Macau, so: chá." In the network's ten languages: 6 say cha (zh, hi, ur, ru, ja, pt) and 4 say te (es, fr, de, it), each spoken by its Ten Tongues voice | Tea in different languages: chai or tea? |
| **E1** | everyday science | D stacked: top WALK (orange), bottom RUN (blue). The same original stick figure in both, a "DROPS" counter each, vertical rain | (a) who's right? | "You walk home in the rain. Your friend runs. Who gets wetter?" Both are mid-stride | The runner's counter climbs faster at first (the obvious worry). The runner then reaches the door and their counter freezes, while the walker's keeps climbing | "Running: fewer drops. Exception: a tailwind." The percentage is computed from Bocci's model for 100 m [sim] | Is it better to run or walk in the rain? |
| **I1** | ideas | E self-building bar chart: 9 bins (1-9). Country population numbers drop in with name chips | (b) prediction | "Countries' populations: start with 1 or 9?" Bins 1 and 9 are marked as the two options | Bin 1 towers at about 30%; bin 9 stays near 5%. The Benford curve is drawn over the bars | "Starts with 1: about 6x as often as 9. Benford's law." The counts come from UN WPP data, and the exact figure is computed at build time | Benford's law: which first digit wins? |
| **B1** | behaviour | B two lanes with a closure, top-down: top MERGE EARLY (orange, the polite answer), bottom ZIPPER (blue). Same car inflow, and a "BACKUP" length counter each | (a) who's right? | "Lane closed ahead. Merge early or at the end?" Cars are already queuing | The early-merge queue stretches back past the zipper queue, while the zipper lanes stay half as long | "Both lanes to the end, then take turns: up to 40% shorter backups (MnDOT). Light traffic: merge early." [sim tuned to the MnDOT range; label MODEL] | Zipper merge or early merge? |

**Why these five:**
- Each one covers a different vertical, scene type and colour story.
- All five have D2 demand and a strong source.
- Three of them (S1, E1, B1) carry a live counter that flips, which is the structure every ref shares.
- L1 reuses the Ten Tongues voices on the network's own languages (Russian and Japanese lead our per-language medians), so the native words are the audio payoff (voice.md section 1).
- I1 is the only one whose number comes from a dataset rather than a model. scripts.md must compute it from UN WPP before writing the verdict.

**Reserves** (in order; swap one in if a pick fails QA or the owner vetoes it): B5 Galton (11), E3 ice blocks (10), B3 phantom jam (10), L3 39 bits/s (10), B2 bystanders (10), E5 fan (10).

## 4. Rules for the next 25 ideas (feeds the pipeline's ideation prompt)
1. Write the question first, as a viewer would type it. Run the autocomplete check (seo.md section 2) and log the D score.
2. The answer must flip a common belief and be backed by a strong source. If the truth is "it's disputed" (E4) or "it depends" (E2), score G at most 2. Those make weak Shorts.
3. The answer has to be visible: a counter, bar, queue or route that changes before the voice says it. If only narration can deliver it, V scores 1 or less, and the idea is dropped.
4. Rotate the scene types and verticals (animation.md section 9). Never repeat a ref's structure.
5. A [sim] number shows the "MODEL" label. Any number quoted from a source must match it.

## Uncertainties
- Autocomplete shows that a phrase gets typed, not how much. A D2 for "zipper merge" and a D2 for "pineapple in different languages" may hide demand that differs 100-fold. The check also ran from one location on one day, and results are personalised by region.
- The scoring weights are ours and untested. The real test is Studio's "viewed vs swiped" and views over a batch of 10 (seo.md section 9).
- S1: the Physics Today piece is a magazine commentary, not a peer-reviewed paper. Its "every planet" claim and its numbers rest on circular, coplanar orbits; the Wolfram demo says it corrects the original figure. Our sim must state its model.
- E1: the drop percentage depends on the speeds, body shape and wind we choose. Bocci's general conclusion is "run", but the exact number is our model's.
- B1: MnDOT gives "up to 40-50%", which is not a typical value, and zipper merging helps only in congested traffic. The sim must not show a bigger gain than MnDOT's range.
- I1: country populations are the textbook example of Benford's law (Sandron 2002), but I did not compute the actual first-digit counts from UN WPP. The "about 6x" figure is Benford's prediction, not yet our data.
- L1: WALS gives the counts and the Portugal-Macau account. The specific words in our ten languages come from our own knowledge plus the Ten Tongues pipeline, so verify each against a dictionary before scripting.
- L2 and L6 rely on weak etymology sources (Wiktionary, Language Log, Dictionary.com). L5's effect is small and its replication is mixed.
- None of these ideas has been tested in the animated format. Our evidence for which topics pull views comes only from stock-footage and word-card Shorts.

Sources: [Physics Today: Venus is not Earth's closest neighbor](https://physicstoday.aip.org/opinion/venus-is-not-earths-closest-neighbor) · [Wolfram demo: closest planet](https://demonstrations.wolfram.com/VenusIsNotTheEarthsClosestPlanetaryNeighbor/) · [Live Science on Mercury](https://www.livescience.com/65002-closest-planet-earth.html) · [NASA: hard to go to the Sun](https://www.nasa.gov/solar-system/its-surprisingly-hard-to-go-to-the-sun/) · [NASA: Gemini IV](https://www.nasa.gov/mission/gemini-iv) · [WALS ch. 138 Tea](https://wals.info/chapter/138) · [Wiktionary パン](https://www.wiktionary.com/wiki/%E3%83%91%E3%83%B3) · [Language Log: Portuguese words in Japanese](https://languagelog.ldc.upenn.edu/nll/?p=57602) · [Coupé et al. 2019 (PMC)](https://pmc.ncbi.nlm.nih.gov/articles/PMC6984970) · [CNRS release on speech rates](https://www.cnrs.fr/en/press/similar-information-rates-across-languages-despite-divergent-speech-rates) · [Dingemanse et al. 2013 (PMC)](https://pmc.ncbi.nlm.nih.gov/articles/PMC3832628) · [Winawer et al. 2007 (PDF)](https://langcog.stanford.edu/papers/winawer2007.pdf) · [Etymonline: pineapple](https://www.etymonline.com/index.php?term=pineapple) · [Bocci 2012 coverage (Live Science)](https://www.livescience.com/34088-science-raining-run-walk.html) · [ZME Science on Bocci](https://www.zmescience.com/science/physics/better-run-or-walk-in-rain-24072012) · [Memorial Univ.: coffee cooling](https://www.engr.mun.ca/~ggeorge/CoffeeCooling.pdf) · [Purdue demo 3B-05](https://www.physics.purdue.edu/demos/display_page.php?item=3B-05) · [UCSB demo: ice melting blocks](https://web.physics.ucsb.edu/~lecturedemonstrations/Composer/Pages/52.10.html) · [Burridge & Linden 2016 (PMC)](https://pmc.ncbi.nlm.nih.gov/articles/PMC5121640) · [Chemistry World on Mpemba](https://www.chemistryworld.com/news/mpemba-effect-in-hot-water-after-doubt-cast-on-its-existence/2500087.article) · [DOE: fans for cooling (archived)](https://webarchive.library.unt.edu/web/20161227070401/https://energy.gov/energysaver/fans-cooling) · [Benford's law (arXiv survey)](https://arxiv.org/pdf/math/0612627v16) · [Sandron 2002 (IRD)](https://www.documentation.ird.fr/hor/fdi:010047711) · [MnDOT: zipper merge](https://www.dot.state.mn.us/zippermerge/) · [MnDOT: late merge sheet](https://www.dot.state.mn.us/trafficeng/workzone/doc/When-latemerge-zipper.pdf) · [Philpot et al. 2020](https://ore.exeter.ac.uk/repository/handle/10871/37604) · [Sugiyama et al. 2008 (ScienceDaily)](https://sciencedaily.com/releases/2008/03/080304075707.htm) · [Wallis 2014, Galton's competition](https://projecteuclid.org/euclid.ss/1411437521) · [Galton 1907 Vox Populi](https://galton.org/cgi-bin/searchImages/search/essays/pages/galton-1907-vox-populi_1.htm) · YouTube autocomplete (suggestqueries, ds=yt, 2026-12-03) · docs/growth-log.md (2026-12-01 to 12-02) · channels/tentongues/channel.json · lab/rnd/hooks.md, voice.md, covers.md, seo.md, animation.md · lab/refs/

COMPLETE
