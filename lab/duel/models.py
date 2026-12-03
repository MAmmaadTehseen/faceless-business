"""lab/duel/models.py: named, tested models that produce the series for a duel Short.

Each model: f(params) -> {"t_end": {A, B}, "series": fn(option, t) -> {part: grams}, "final": {...}}.
Run the tests: .venv/bin/python lab/duel/models.py
"""
from __future__ import annotations

import math


def rain_run_walk(p: dict) -> dict:
    """Run or walk in vertical rain (no wind), the textbook two-surface model.

    top   = top_area * rain_flux * time_in_rain          (water falling onto head and shoulders)
    front = front_area * drop_density * distance        (water you sweep up by moving through the drops)
    rain_flux    [g/m2/s] = rate [mm/h] / 3600 * 1000 g/L  (1 mm over 1 m2 = 1 L)
    drop_density [g/m3]   = rain_flux / drop_speed
    Front water does not depend on speed: faster = more drops per second, for fewer seconds.
    """
    flux = p["rain_mm_per_h"] / 3600.0 * 1000.0            # g per m2 per s
    density = flux / p["drop_speed_m_s"]                     # g per m3 of air
    d = p["distance_m"]
    speeds = {k: p["speed_m_s"][k] for k in ("A", "B")}
    t_end = {k: d / v for k, v in speeds.items()}

    def series(k: str, t: float) -> dict:
        t = min(max(t, 0.0), t_end[k])
        x = speeds[k] * t
        top = p["top_area_m2"] * flux * t
        front = p["front_area_m2"] * density * x
        return {"top": top, "front": front, "total": top + front, "x": x}

    final = {k: series(k, t_end[k]) for k in speeds}
    return {"t_end": t_end, "series": series, "final": final,
            "derived": {"flux_g_m2_s": flux, "density_g_m3": density}}


MODELS = {"rain_run_walk": rain_run_walk}


def _test():
    p = {"distance_m": 100, "speed_m_s": {"A": 4.0, "B": 1.4}, "rain_mm_per_h": 10, "drop_speed_m_s": 6,
         "top_area_m2": 0.14, "front_area_m2": 0.7}
    m = rain_run_walk(p)
    # hand derivation: flux 10/3600 kg/m2/s = 2.7778 g/m2/s; density 0.46296 g/m3
    assert math.isclose(m["derived"]["flux_g_m2_s"], 2.77778, rel_tol=1e-4)
    assert math.isclose(m["derived"]["density_g_m3"], 0.462963, rel_tol=1e-4)
    fa, fb = m["final"]["A"], m["final"]["B"]
    assert math.isclose(fa["front"], fb["front"], rel_tol=1e-12), "front water must not depend on speed"
    assert math.isclose(fa["front"], 0.7 * 0.462963 * 100, rel_tol=1e-4)            # 32.41 g
    assert math.isclose(fa["top"], 0.14 * 2.77778 * 25, rel_tol=1e-4)               # 9.72 g
    assert math.isclose(fb["top"], 0.14 * 2.77778 * 100 / 1.4, rel_tol=1e-4)        # 27.78 g
    assert fa["total"] < fb["total"]
    # monotone, clamped at arrival, linear in time
    s = [m["series"]("B", t)["total"] for t in range(0, 90)]
    assert all(b >= a for a, b in zip(s, s[1:])) and s[-1] == s[-2]
    assert math.isclose(m["series"]("A", 12.5)["front"] * 2, fa["front"], rel_tol=1e-12)
    # doubling the rain doubles everything; wind-free model has no speed term in front water
    p2 = dict(p, rain_mm_per_h=20)
    assert math.isclose(rain_run_walk(p2)["final"]["B"]["total"], 2 * fb["total"], rel_tol=1e-12)
    p3 = dict(p, speed_m_s={"A": 8.0, "B": 1.4})
    assert math.isclose(rain_run_walk(p3)["final"]["A"]["front"], fa["front"], rel_tol=1e-12)
    print("models ok:", {k: {q: round(v, 2) for q, v in m["final"][k].items()} for k in "AB"})


if __name__ == "__main__":
    _test()
