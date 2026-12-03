# planet: fact table (computed by lab/facts_planet.py)

Model: circular, concentric, coplanar orbits; constant speed. Sources: NASA Planetary Fact Sheet (https://nssdc.gsfc.nasa.gov/planetary/factsheet/), Physics Today 2019 (https://physicstoday.aip.org/opinion/venus-is-not-earths-closest-neighbor).

| claim | value | how | label |
|---|---|---|---|
| Orbit radius Mercury / Venus | 0.387 / 0.723 AU | NASA fact sheet 57.9 and 108.2 million km over Earth's 149.6 | strong (NASA) + arithmetic |
| Periods Mercury / Venus / Earth | 88.0 / 224.7 / 365.2 d | NASA fact sheet | strong |
| Venus cycle (synodic) | 584.1 d | 1/(1/224.7 - 1/365.2) | arithmetic |
| Run length | 5 cycles = 2920.3 d = 8.0 yr (screen: YEAR 8) | arithmetic | [sim] |
| Venus closest / farthest | 0.28 / 1.72 AU | 1 - r, 1 + r | arithmetic (F5) |
| Mercury closest / farthest | 0.61 / 1.39 AU | 1 - r, 1 + r | arithmetic |
| Frame-0 NOW chips | Venus 0.28, Mercury 1.35 AU | sim day 0 (Mercury start angle 210 deg, our choice) | [sim] |
| Averages cross | day 255; re-cross later: False (smallest lead after: +0.001 AU) | sim | [sim] |
| 8-year averages | Venus 1.1358 -> 1.14, Mercury 1.0391 -> 1.04 AU | sim | [sim], matches Physics Today 2019 |
| Long-run means | Venus 1.1358, Mercury 1.0378 AU | integral over all phases | arithmetic |
| Delta chip | -0.10 AU | 1.14 - 1.04 (rounded values shown) | [sim] |
| On screen, million km (x 149.6) | 8-yr avg Venus 169.9 -> 170, Mercury 155.4 -> 155; gap 15; Venus closest 41.4 -> 41; Mercury range 91.7-207.5; Physics Today 1.14/1.04 AU = 170.5/155.6 | AU x 149.6 million km (NASA: Earth's semi-major axis) | [sim] + arithmetic |
| Averages nearly meet again | day 713: gap 0.0057 AU = 0.9 million km; never re-cross | sim, lab/facts_planet.py scan | [sim] |
| Mercury closest to every other planet | not stated in this cut | Physics Today 2019 (Stockman, Monroe & Cordner) | weak (magazine); Earth case checked here: Mercury 1.038, Venus 1.136, Mars 1.693, Jupiter 5.251, Saturn 9.563, Uranus 19.203, Neptune 30.078 |

QA: venus_final_within_0.02_of_1.14=True, mercury_final_within_0.02_of_1.04=True, delta_shown=0.10, mercury_closest_on_average_to_earth=True
