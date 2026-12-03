"""lab/facts_planet.py: every number the 'planet' Short states, computed here.

Model (scripts.md S1, F2): circular, concentric, coplanar orbits, constant speed.
Inputs: NASA Planetary Fact Sheet (semi-major axis in 10^6 km, sidereal period in days).
  https://nssdc.gsfc.nasa.gov/planetary/factsheet/
Outputs: lab/out/planet/facts.json and lab/build/planet-facts.md

The sim functions (state_at, running averages) are imported by lab/s_planet.py so
the numbers on screen are the same numbers checked here.

Usage: .venv/bin/python lab/facts_planet.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent

# NASA Planetary Fact Sheet (metric), fetched values as printed there.
NASA = {
    "Mercury": {"a_1e6km": 57.9, "period_d": 88.0},
    "Venus": {"a_1e6km": 108.2, "period_d": 224.7},
    "Earth": {"a_1e6km": 149.6, "period_d": 365.2},
}
AU_1e6KM = 149.6  # Earth's semi-major axis = 1 AU in this model
R = {k: v["a_1e6km"] / AU_1e6KM for k, v in NASA.items()}       # AU
P = {k: v["period_d"] for k, v in NASA.items()}                   # days
SYN_VENUS = 1 / (1 / P["Venus"] - 1 / P["Earth"])                 # synodic period, days
SYN_MERCURY = 1 / (1 / P["Mercury"] - 1 / P["Earth"])
CYCLES = 5
RUN_DAYS = CYCLES * SYN_VENUS                                      # 5 Venus cycles

# Start state. Venus at inferior conjunction (closest pass). Mercury placed so the
# frame-0 picture reads "Venus obviously wins": Mercury on the far side of the Sun
# (angle from the Earth-Sun line, measured at the Sun).
PHASE0 = {"Earth": 0.0, "Venus": 0.0, "Mercury": math.radians(210.0)}
# Earth's direction on screen at day 0: straight below the Sun (6 o'clock) so the
# Earth sits in the lower stage and Venus between it and the Sun.
SCREEN_BASE = math.pi / 2      # SVG angle (y down): +pi/2 = straight down


def angle(body: str, day: float) -> float:
    """Heliocentric angle in radians (counter-clockwise in the model)."""
    return PHASE0[body] + 2 * math.pi * day / P[body]


def pos(body: str, day: float) -> tuple[float, float]:
    """Heliocentric position in AU (model coordinates)."""
    a = angle(body, day)
    return R[body] * math.cos(a), R[body] * math.sin(a)


def dist(body: str, day: float | np.ndarray):
    """Earth-to-body distance in AU (vectorised)."""
    d = np.asarray(day, dtype=float)
    ae = PHASE0["Earth"] + 2 * np.pi * d / P["Earth"]
    ab = PHASE0[body] + 2 * np.pi * d / P[body]
    return np.sqrt(1 + R[body] ** 2 - 2 * R[body] * np.cos(ab - ae))


def running(body: str, days: np.ndarray, step: float = 0.05):
    """Exact-ish running time-average, min and max of the distance from day 0.

    Integrates dist() on a fine grid (step days, trapezoid) and samples at `days`.
    """
    end = float(np.max(days))
    grid = np.arange(0.0, end + step, step)
    d = dist(body, grid)
    cum = np.concatenate([[0.0], np.cumsum((d[1:] + d[:-1]) / 2 * step)])
    avg = np.where(grid > 0, cum / np.maximum(grid, 1e-12), d[0])
    mn = np.minimum.accumulate(d)
    mx = np.maximum.accumulate(d)
    return (np.interp(days, grid, avg), np.interp(days, grid, mn),
            np.interp(days, grid, mx), np.interp(days, grid, d))


def long_run_mean(r: float) -> float:
    """Mean distance between circular coplanar orbits of radius 1 and r over all
    relative phases: (1/2pi) * integral sqrt(1 + r^2 - 2 r cos t) dt."""
    t = np.linspace(0, 2 * np.pi, 2_000_001)
    return float(np.trapezoid(np.sqrt(1 + r * r - 2 * r * np.cos(t)), t) / (2 * np.pi))


def compute() -> dict:
    days = np.arange(0.0, RUN_DAYS + 0.01, 0.25)
    av_v, mn_v, mx_v, now_v = running("Venus", days)
    av_m, mn_m, mx_m, now_m = running("Mercury", days)
    lead = av_v - av_m
    # first day the running averages cross (Venus becomes larger)
    cross_idx = int(np.argmax(lead > 0))
    cross_day = float(days[cross_idx])
    # does Venus's average ever drop back under Mercury's afterwards?
    after = lead[cross_idx + 1:]
    recross = bool(np.any(after <= 0))
    later = days[cross_idx:] > cross_day + 60          # after the cross has settled
    near_idx = int(np.argmin(np.where(later, lead[cross_idx:], 9)))
    # all eight planets' mean distances from Earth (F3 check, circular model)
    planets_au = {"Mercury": 0.387, "Venus": 0.723, "Mars": 1.524, "Jupiter": 5.203,
                  "Saturn": 9.537, "Uranus": 19.19, "Neptune": 30.07}
    means_from_earth = {}
    for k, a in planets_au.items():
        # mean distance between orbits of radius 1 and a == a * mean(1, 1/a)
        means_from_earth[k] = round(long_run_mean(a) if a < 1 else a * long_run_mean(1 / a), 3)
    facts = {
        "model": "circular, concentric, coplanar orbits; constant speed",
        "inputs_nasa": NASA,
        "r_au": {k: round(v, 4) for k, v in R.items()},
        "synodic_days": {"Venus": round(SYN_VENUS, 1), "Mercury": round(SYN_MERCURY, 1)},
        "run_days": round(RUN_DAYS, 1),
        "run_years": round(RUN_DAYS / P["Earth"], 2),
        "cycle_days": [round(SYN_VENUS * (i + 1), 1) for i in range(CYCLES)],
        "venus_min_au": round(1 - R["Venus"], 3),
        "venus_max_au": round(1 + R["Venus"], 3),
        "mercury_min_au": round(1 - R["Mercury"], 3),
        "mercury_max_au": round(1 + R["Mercury"], 3),
        "start_now_au": {"Venus": round(float(now_v[0]), 3), "Mercury": round(float(now_m[0]), 3)},
        "final_avg_au": {"Venus": round(float(av_v[-1]), 4), "Mercury": round(float(av_m[-1]), 4)},
        "long_run_mean_au": {"Venus": round(long_run_mean(R["Venus"]), 4),
                              "Mercury": round(long_run_mean(R["Mercury"]), 4)},
        "cross_day": cross_day,
        "recross_after_cross": recross,
        "min_lead_after_cross_au": round(float(after.min()), 4),
        "closest_approach_later": {"day": float(days[cross_idx:][near_idx]),
                                   "lead_au": round(float(lead[cross_idx:][near_idx]), 4)},
        "mean_from_earth_all_au": means_from_earth,
        "physics_today_2019": {"Venus": 1.14, "Mercury": 1.04},
    }
    fv, fm = facts["final_avg_au"]["Venus"], facts["final_avg_au"]["Mercury"]
    # On screen the Short uses million km (counters must be whole numbers): AU x 149.6.
    km = lambda au: round(au * AU_1e6KM, 1)  # noqa: E731
    facts["mkm"] = {
        "venus_final_avg": km(fv), "mercury_final_avg": km(fm),
        "venus_closest": km(1 - R["Venus"]), "venus_farthest": km(1 + R["Venus"]),
        "mercury_closest": km(1 - R["Mercury"]), "mercury_farthest": km(1 + R["Mercury"]),
        "start_now_venus": km(float(now_v[0])), "start_now_mercury": km(float(now_m[0])),
        "physics_today_venus": km(1.14), "physics_today_mercury": km(1.04),
    }
    facts["shown"] = {
        "venus_avg": round(km(fv)), "mercury_avg": round(km(fm)),
        "delta": round(km(fv)) - round(km(fm)), "venus_closest": round(km(1 - R["Venus"])),
    }
    facts["qa"] = {
        "venus_final_within_0.02_of_1.14": abs(fv - 1.14) <= 0.02,
        "mercury_final_within_0.02_of_1.04": abs(fm - 1.04) <= 0.02,
        "delta_shown": f"{round(fv, 2) - round(fm, 2):.2f}",
        "mercury_closest_on_average_to_earth": min(means_from_earth, key=means_from_earth.get) == "Mercury",
    }
    return facts


def write_md(f: dict, out: Path) -> None:
    fv, fm = f["final_avg_au"]["Venus"], f["final_avg_au"]["Mercury"]
    rows = [
        ("Orbit radius Mercury / Venus", f"{f['r_au']['Mercury']:.3f} / {f['r_au']['Venus']:.3f} AU",
         "NASA fact sheet 57.9 and 108.2 million km over Earth's 149.6", "strong (NASA) + arithmetic"),
        ("Periods Mercury / Venus / Earth", "88.0 / 224.7 / 365.2 d", "NASA fact sheet", "strong"),
        ("Venus cycle (synodic)", f"{f['synodic_days']['Venus']} d", "1/(1/224.7 - 1/365.2)", "arithmetic"),
        ("Run length", f"5 cycles = {f['run_days']} d = {f['run_years']} yr (screen: YEAR 8)", "arithmetic", "[sim]"),
        ("Venus closest / farthest", f"{f['venus_min_au']:.2f} / {f['venus_max_au']:.2f} AU", "1 - r, 1 + r", "arithmetic (F5)"),
        ("Mercury closest / farthest", f"{f['mercury_min_au']:.2f} / {f['mercury_max_au']:.2f} AU", "1 - r, 1 + r", "arithmetic"),
        ("Frame-0 NOW chips", f"Venus {f['start_now_au']['Venus']:.2f}, Mercury {f['start_now_au']['Mercury']:.2f} AU",
         "sim day 0 (Mercury start angle 210 deg, our choice)", "[sim]"),
        ("Averages cross", f"day {f['cross_day']:.0f}; re-cross later: {f['recross_after_cross']}"
         f" (smallest lead after: {f['min_lead_after_cross_au']:+.3f} AU)", "sim", "[sim]"),
        ("8-year averages", f"Venus {fv:.4f} -> 1.14, Mercury {fm:.4f} -> 1.04 AU", "sim", "[sim], matches Physics Today 2019"),
        ("Long-run means", f"Venus {f['long_run_mean_au']['Venus']}, Mercury {f['long_run_mean_au']['Mercury']} AU",
         "integral over all phases", "arithmetic"),
        ("Delta chip", f"-{f['qa']['delta_shown']} AU", "1.14 - 1.04 (rounded values shown)", "[sim]"),
        ("On screen, million km (x 149.6)",
         f"8-yr avg Venus {f['mkm']['venus_final_avg']} -> {f['shown']['venus_avg']}, Mercury "
         f"{f['mkm']['mercury_final_avg']} -> {f['shown']['mercury_avg']}; gap {f['shown']['delta']}; "
         f"Venus closest {f['mkm']['venus_closest']} -> {f['shown']['venus_closest']}; "
         f"Mercury range {f['mkm']['mercury_closest']}-{f['mkm']['mercury_farthest']}; "
         f"Physics Today 1.14/1.04 AU = {f['mkm']['physics_today_venus']}/{f['mkm']['physics_today_mercury']}",
         "AU x 149.6 million km (NASA: Earth's semi-major axis)", "[sim] + arithmetic"),
        ("Averages nearly meet again", f"day {f['closest_approach_later']['day']:.0f}: gap "
         f"{f['closest_approach_later']['lead_au']:.4f} AU = {f['closest_approach_later']['lead_au'] * AU_1e6KM:.1f} million km; never re-cross",
         "sim, lab/facts_planet.py scan", "[sim]"),
        ("Mercury closest to every other planet", "not stated in this cut", "Physics Today 2019 (Stockman, Monroe & Cordner)",
         "weak (magazine); Earth case checked here: "
         + ", ".join(f"{k} {v}" for k, v in f["mean_from_earth_all_au"].items())),
    ]
    lines = ["# planet: fact table (computed by lab/facts_planet.py)", "",
             "Model: " + f["model"] + ". Sources: NASA Planetary Fact Sheet "
             "(https://nssdc.gsfc.nasa.gov/planetary/factsheet/), Physics Today 2019 "
             "(https://physicstoday.aip.org/opinion/venus-is-not-earths-closest-neighbor).", "",
             "| claim | value | how | label |", "|---|---|---|---|"]
    lines += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in rows]
    lines += ["", "QA: " + ", ".join(f"{k}={v}" for k, v in f["qa"].items()), ""]
    out.write_text("\n".join(lines))


def main() -> None:
    f = compute()
    od = REPO / "lab" / "out" / "planet"
    od.mkdir(parents=True, exist_ok=True)
    (od / "facts.json").write_text(json.dumps(f, indent=1))
    write_md(f, REPO / "lab" / "build" / "planet-facts.md")
    print(json.dumps({k: f[k] for k in ("start_now_au", "cross_day", "recross_after_cross",
                                         "min_lead_after_cross_au", "final_avg_au",
                                         "long_run_mean_au", "qa", "mean_from_earth_all_au")}, indent=1))
    assert all(v for k, v in f["qa"].items() if k != "delta_shown"), "QA failed"


if __name__ == "__main__":
    main()
