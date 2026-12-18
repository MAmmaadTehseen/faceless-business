"""lab/toon/sound.py: every sound of a wordless cartoon, synthesised in code (no samples, no licences to track).

- SFX: boing, slide whistle, pop, thud, bonk, crash, smash, splash, drip, whoosh, ding, squeak, hiss, click, clank,
  tick, gulp, munch, rattle, kettle whistle, alarm, record scratch, dun-dun, rimshot, snore, toast pop, squawk ...
- Voices: non-language grunts. A glottal pulse train with an expression-shaped pitch contour goes through vowel
  formant filters (a/e/i/o/u/m). No consonants and no syllable sequences, so it is never a word in any language.
- Music: one leitmotif per character (its own instrument) + a quiet underscore per series built from the
  series' chord progression; the underscore stops dead on a 'take' (shocked) and comes back.
- Mix: summed, peak-safe, then two-pass loudnorm to -14 LUFS / -1.5 dBTP (same targets as lab/kit/audio.py).

API: build(cues, series, total_s, out_wav, seed) -> stats dict.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

import engine

RATE = 48000


# ------------------------------------------------------------------ helpers
def _t(dur: float) -> np.ndarray:
    return np.arange(int(dur * RATE)) / RATE


def env(n: int, a: float = 0.005, d: float = 8.0) -> np.ndarray:
    t = np.arange(n) / RATE
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t * d)


def osc(freq, dur: float | None = None, shape: str = "sine") -> np.ndarray:
    f = np.asarray(freq, dtype=float)
    if f.ndim == 0:
        f = np.full(int(dur * RATE), float(f))
    ph = np.cumsum(f) / RATE
    if shape == "sine":
        return np.sin(2 * np.pi * ph)
    if shape == "saw":
        return 2 * (ph % 1) - 1
    if shape == "square":
        return np.sign(np.sin(2 * np.pi * ph))
    if shape == "tri":
        return 2 * np.abs(2 * (ph % 1) - 1) - 1
    raise ValueError(shape)


def spectral(x: np.ndarray, gain_fn, n: int = 1024, hop: int = 256) -> np.ndarray:
    """time-varying filter: gain_fn(times[F], freqs[K]) -> gains[F, K]; STFT, multiply, overlap-add"""
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    pad = np.pad(x, (n, n))
    win = np.hanning(n)
    starts = np.arange(0, len(pad) - n, hop)
    frames = np.stack([pad[s:s + n] * win for s in starts])
    spec = np.fft.rfft(frames, axis=1)
    freqs = np.fft.rfftfreq(n, 1 / RATE)
    times = (starts + n / 2 - n) / RATE
    spec *= gain_fn(times, freqs)
    out = np.zeros(len(pad))
    norm = np.zeros(len(pad))
    fr = np.fft.irfft(spec, n=n, axis=1)
    for i, s in enumerate(starts):
        out[s:s + n] += fr[i] * win
        norm[s:s + n] += win ** 2
    out = out / np.maximum(norm, 1e-3)
    return out[n:n + len(x)]


def band(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    return spectral(x, lambda t, f: ((f >= lo) & (f <= hi)).astype(float)[None, :] * np.ones((len(t), 1)))


def noise(dur: float, rng) -> np.ndarray:
    return rng.standard_normal(int(dur * RATE))


def add_at(x: np.ndarray, s: int, y: np.ndarray) -> None:
    """mix y into x starting at sample s, clipped to x (never fails at the edges)"""
    if s >= len(x) or s + len(y) <= 0:
        return
    a, b = max(0, s), min(len(x), s + len(y))
    x[a:b] += y[a - s:b - s]


def norm(x: np.ndarray, peak: float = 1.0) -> np.ndarray:
    m = np.max(np.abs(x)) if len(x) else 0
    return x * (peak / m) if m > 0 else x


def mtof(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


# ------------------------------------------------------------------ SFX
def boing(pitch: float = 190, dur: float = 0.55) -> np.ndarray:
    t = _t(dur)
    f = pitch * (1 + 0.9 * (1 - np.exp(-t * 9))) * (1 + 0.12 * np.exp(-t * 5) * np.sin(2 * np.pi * 22 * t))
    return (osc(f + 0 * t) + 0.3 * osc(2 * f + 0 * t)) * env(len(t), 0.003, 6)


def slide(up: bool = True, dur: float = 0.5) -> np.ndarray:
    t = _t(dur)
    u = t / dur
    f = (500 + 1100 * u ** 1.3) if up else (1600 - 1150 * u ** 0.8)
    f = f * (1 + 0.025 * np.sin(2 * np.pi * 6 * t))
    a = np.minimum(1, u * 12) * np.minimum(1, (1 - u) * 10)
    return (osc(f + 0 * t) + 0.15 * osc(2 * f + 0 * t)) * a


def pop() -> np.ndarray:
    t = _t(0.09)
    return osc(900 * np.exp(-t * 30) + 250 + 0 * t) * env(len(t), 0.001, 45)


def thud(soft: bool = False) -> np.ndarray:
    t = _t(0.35)
    x = osc(45 + 80 * np.exp(-t * 25) + 0 * t) * env(len(t), 0.002, 11)
    x[: int(0.01 * RATE)] += np.random.default_rng(3).standard_normal(int(0.01 * RATE)) * 0.3
    return x * (0.55 if soft else 1.0)


def bonk() -> np.ndarray:
    t = _t(0.3)
    return (osc(520 + 0 * t) * env(len(t), 0.001, 22) + 0.6 * osc(783 + 0 * t) * env(len(t), 0.001, 30) + 0.7 * thud()[: len(t)])


def metal(parts, dur: float, decay: float, rng) -> np.ndarray:
    t = _t(dur)
    x = sum(osc(p + 0 * t) * env(len(t), 0.001, decay * (1 + i * 0.4)) * (1 / (1 + i * 0.5)) for i, p in enumerate(parts))
    return x + band(noise(dur, rng), 2000, 9000) * env(len(t), 0.001, 30) * 0.3


def crash(rng) -> np.ndarray:
    dur = 1.0
    t = _t(dur)
    nz = band(noise(dur, rng), 400, 7000) * env(len(t), 0.002, 5)
    return 0.8 * nz + 0.5 * metal([341, 517, 789, 1123, 1607], dur, 5, rng) + 0.8 * np.pad(thud(), (0, len(t) - len(thud())))


def smash(rng) -> np.ndarray:
    dur = 0.8
    t = _t(dur)
    x = band(noise(dur, rng), 2500, 12000) * env(len(t), 0.001, 9) * 0.8
    for _ in range(14):
        s = int(rng.uniform(0, 0.4) * RATE)
        p = np.sin(2 * np.pi * rng.uniform(2500, 6500) * _t(0.12)) * env(int(0.12 * RATE), 0.0005, 40) * rng.uniform(0.2, 0.5)
        add_at(x, s, p)
    return x


def splash(rng) -> np.ndarray:
    dur = 0.7
    t = _t(dur)
    x = band(noise(dur, rng), 300, 5000) * env(len(t), 0.004, 6)
    for _ in range(6):
        s = int(rng.uniform(0.05, 0.5) * RATE)
        b = osc(np.linspace(600, 1600, int(0.05 * RATE))) * env(int(0.05 * RATE), 0.001, 50) * 0.3
        add_at(x, s, b)
    return x


def drip() -> np.ndarray:
    t = _t(0.22)
    f = 900 + 1300 * (1 - np.exp(-t * 60))
    return osc(f + 0 * t) * env(len(t), 0.0008, 22)


def whoosh(rng, dur: float = 0.3) -> np.ndarray:
    dur = max(0.15, min(1.0, dur))
    x = noise(dur, rng)
    c = lambda t: 300 + 4500 * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2   # noqa: E731
    y = spectral(x, lambda t, f: np.exp(-((f[None, :] - c(t)[:, None]) / (0.6 * c(t)[:, None])) ** 2))
    return y * np.sin(np.pi * np.linspace(0, 1, len(y))) ** 2


def bell(f0: float, dur: float = 1.0, decay: float = 4) -> np.ndarray:
    t = _t(dur)
    return sum(osc(f0 * k + 0 * t) * env(len(t), 0.001, decay * (1 + i)) * a for i, (k, a) in enumerate([(1, 1), (2.76, 0.4), (5.4, 0.2), (8.9, 0.08)]))


def squeak() -> np.ndarray:
    t = _t(0.16)
    return osc(2500 + 500 * np.sin(2 * np.pi * 30 * t) + 0 * t) * env(len(t), 0.003, 18)


def hiss(rng, dur: float = 0.9) -> np.ndarray:
    t = _t(dur)
    return band(noise(dur, rng), 3000, 12000) * np.minimum(1, t / 0.08) * np.exp(-t * 2)


def click() -> np.ndarray:
    t = _t(0.03)
    return osc(2200 + 0 * t) * env(len(t), 0.0003, 160) + osc(5200 + 0 * t) * env(len(t), 0.0002, 260) * 0.4


def tick() -> np.ndarray:
    t = _t(0.025)
    return np.sin(2 * np.pi * 2600 * t) * np.exp(-t * 240)


def gulp() -> np.ndarray:
    t = _t(0.28)
    return osc(140 + 260 * np.exp(-t * 14) + 30 * np.sin(2 * np.pi * 18 * t) + 0 * t) * env(len(t), 0.004, 9)


def munch(rng) -> np.ndarray:
    t = _t(0.1)
    return band(noise(0.1, rng), 700, 4000) * env(len(t), 0.002, 30)


def rattle(rng) -> np.ndarray:
    x = np.zeros(int(0.5 * RATE))
    for i in range(12):
        s = int(i * 0.04 * RATE)
        c = click()
        add_at(x, s, c * rng.uniform(0.5, 1))
    return x


def whistle(dur: float = 1.2, rng=None) -> np.ndarray:
    t = _t(dur)
    f = 1700 * (1 + 0.06 * np.minimum(1, t / dur)) * (1 + 0.01 * np.sin(2 * np.pi * 7 * t))
    a = np.minimum(1, t / 0.25) * np.minimum(1, (dur - t) / 0.08)
    x = osc(f + 0 * t) + 0.25 * osc(2 * f + 0 * t)
    if rng is not None:
        x += 0.25 * band(noise(dur, rng), 1500, 5000)
    return x * a


def alarm(dur: float = 1.3) -> np.ndarray:
    t = _t(dur)
    b = bell(2100, dur, 2) + bell(2350, dur, 2)
    return b * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 22 * t)))


def scratch(rng) -> np.ndarray:
    dur = 0.4
    t = _t(dur)
    c = lambda tt: 700 + 2500 * np.abs(np.sin(2 * np.pi * 3.5 * tt))   # noqa: E731
    return spectral(noise(dur, rng), lambda tt, f: np.exp(-((f[None, :] - c(tt)[:, None]) / 300) ** 2)) * env(len(t), 0.002, 3)


def brass(f: float, dur: float) -> np.ndarray:
    t = _t(dur)
    x = sum(osc(f * k + 0 * t) / k ** 0.9 for k in range(1, 9))
    return x * np.minimum(1, t / 0.03) * np.exp(-t * 2.5)


def dun_dun() -> np.ndarray:
    x = np.zeros(int(1.4 * RATE))
    for i, (m, s, d) in enumerate([(43, 0, 0.25), (42, 0.3, 0.25), (38, 0.6, 0.8)]):
        n = brass(mtof(m), d)
        add_at(x, int(s * RATE), n)
    return x


def rimshot(rng) -> np.ndarray:
    x = np.zeros(int(1.0 * RATE))
    for s, f in ((0.0, 160), (0.14, 110)):
        t = _t(0.2)
        tom = osc(f * (1 + 0.5 * np.exp(-t * 30))) * env(len(t), 0.001, 14)
        add_at(x, int(s * RATE), tom)
    cym = band(noise(0.7, rng), 5000, 14000) * env(int(0.7 * RATE), 0.001, 4) * 0.6
    add_at(x, int(0.3 * RATE), cym)
    return x


def stab() -> np.ndarray:
    """the 'take' sting: a short orchestra-hit-like chord"""
    dur = 0.45
    t = _t(dur)
    x = sum(sum(osc(mtof(m) * k + 0 * t) / k for k in range(1, 7)) for m in (55, 62, 67, 74))
    return x * np.minimum(1, t / 0.004) * np.exp(-t * 9)


def zoom_hit() -> np.ndarray:
    t = _t(0.6)
    x = osc(60 + 40 * np.exp(-t * 8) + 0 * t) * env(len(t), 0.005, 5)
    b = brass(mtof(38), 0.4)
    x[: len(b)] += 0.3 * b
    return x


def twinkle() -> np.ndarray:
    x = np.zeros(int(0.9 * RATE))
    for i, m in enumerate((96, 100, 103, 108)):
        b = bell(mtof(m), 0.4, 9) * 0.5
        s = int(i * 0.08 * RATE)
        add_at(x, s, b)
    return x


def flap(rng) -> np.ndarray:
    t = _t(0.1)
    return band(noise(0.1, rng), 150, 1500) * np.sin(np.pi * t / 0.1) ** 2


def step(rig: str, gait: str, rng) -> np.ndarray:
    if rig == "crab":
        x = np.zeros(int(0.06 * RATE))
        for s in (0, 0.03):
            c = click() * 0.5
            add_at(x, int(s * RATE), c)
        return x
    if rig == "gull":
        t = _t(0.06)
        return band(noise(0.06, rng), 200, 2500) * env(len(t), 0.001, 60)
    if rig == "kettle":
        return metal([620, 980, 1530], 0.18, 25, rng) * 0.5
    if rig == "toaster":
        return boing(420, 0.18) * 0.6
    t = _t(0.08)
    return osc(90 + 0 * t) * env(len(t), 0.001, 40)


def snore(rng) -> np.ndarray:
    return voice(np.full(int(1.4 * RATE), 85.0) * (1 + 0.04 * np.sin(np.linspace(0, 40, int(1.4 * RATE)))),
                 [(0, "o"), (1, "u")], 0.9, 0.6, rng, amp=np.sin(np.linspace(0, np.pi, int(1.4 * RATE))) ** 2)


def chase_sting() -> np.ndarray:
    x = np.zeros(int(0.7 * RATE))
    for i, m in enumerate((72, 74, 76, 77, 79, 81, 83, 84)):
        n = marimba(mtof(m), 0.2) * 0.6
        s = int(i * 0.05 * RATE)
        add_at(x, s, n)
    return x


# ------------------------------------------------------------------ voices (wordless grunts)
VOWELS = {"a": (800, 1200, 2600), "e": (500, 1900, 2600), "i": (300, 2300, 3000), "o": (500, 850, 2500),
          "u": (330, 800, 2300), "m": (250, 1100, 2500)}


def voice(f0: np.ndarray, vowels: list[tuple[float, str]], formant: float, rough: float, rng,
          amp: np.ndarray | None = None) -> np.ndarray:
    """f0 per sample; vowels = [(time fraction 0..1, vowel)] interpolated; formant scales the vocal tract."""
    n = len(f0)
    dur = n / RATE
    jit = 1 + 0.01 * np.convolve(rng.standard_normal(n), np.ones(400) / 400, "same")
    src = osc(f0 * jit, shape="saw")
    if rough:
        src = src * (1 - rough * 0.5) + rough * rng.standard_normal(n) * 0.6
    keys = sorted(vowels)

    def fm(t):
        u = np.clip(t / dur, 0, 1)
        out = []
        for j in range(3):
            xs = [k[0] for k in keys]
            ys = [VOWELS[k[1]][j] * formant for k in keys]
            out.append(np.interp(u, xs, ys))
        nas = np.interp(u, [k[0] for k in keys], [1.0 if k[1] == "m" else 0.0 for k in keys])
        return out, nas

    def gain(t, f):
        (F1, F2, F3), nas = fm(t)
        g = np.zeros((len(t), len(f)))
        for F, A in ((F1, 1.0), (F2, 0.6), (F3, 0.25)):
            bw = 60 + 0.08 * F
            g += A * np.exp(-((f[None, :] - F[:, None]) / bw[:, None]) ** 2)
        lp = 1 / (1 + (f[None, :] / (350 * formant)) ** 4)   # closed-mouth hum for 'm'
        g = g * (1 - nas[:, None]) + nas[:, None] * lp * 1.2
        return g * (f[None, :] > 70)

    y = spectral(src, gain)
    a = np.minimum(1, np.arange(n) / (0.02 * RATE)) * np.minimum(1, (n - np.arange(n)) / (0.04 * RATE))
    if amp is not None:
        a = a * amp
    return norm(y * a)


def grunt(expr: str, v: dict, rig: str, rng, dur: float = 1.0) -> np.ndarray:
    """expression -> pitch contour + vowel shape. Short, wordless, per-character pitch/timbre."""
    b, fmt, rough = v["f0"], v["formant"], v.get("rough", 0.0)

    def seg(d, f_from, f_to, vow, vib=0.0, vibf=7.0):
        n = int(d * RATE)
        t = np.arange(n) / RATE
        f = b * np.geomspace(f_from, f_to, n) * (1 + vib * np.sin(2 * np.pi * vibf * t))
        return voice(f, vow, fmt, rough, rng)

    def cat(*parts, gap=0.05):
        out = []
        for p in parts:
            out += [p, np.zeros(int(gap * RATE))]
        return np.concatenate(out)

    if rig == "gull" and expr in ("angry", "shocked", "happy"):
        n = int(0.42 * RATE)
        t = np.arange(n) / RATE
        f = b * 3.2 * (1 + 0.3 * np.sin(np.pi * t / 0.42)) * (1 + 0.06 * np.sin(2 * np.pi * 28 * t))
        sq = voice(f, [(0, "a"), (1, "a")], 1.3, 0.6, rng)
        return cat(sq, sq * 0.7, gap=0.08) if expr == "happy" else sq
    table = {
        "neutral": lambda: seg(0.28, 1.0, 0.97, [(0, "m"), (1, "m")]),
        "happy": lambda: cat(*[seg(0.1, 1.3 + 0.12 * i, 1.38 + 0.12 * i, [(0, "i"), (1, "i")]) for i in range(3)], gap=0.07),
        "angry": lambda: seg(0.7, 0.85, 0.72, [(0, "m"), (0.3, "a"), (1, "m")], vib=0.05, vibf=30),
        "shocked": lambda: seg(0.3, 1.2, 2.4, [(0, "i"), (1, "i")]),
        "smug": lambda: cat(seg(0.13, 1.1, 1.05, [(0, "m"), (1, "m")]), seg(0.16, 1.05, 0.92, [(0, "m"), (1, "m")]), gap=0.07),
        "sleepy": lambda: seg(1.0, 1.15, 0.6, [(0, "m"), (1, "m")], vib=0.015, vibf=3),
        "scared": lambda: seg(0.7, 1.5, 1.6, [(0, "i"), (1, "i")], vib=0.06, vibf=10),
        "determined": lambda: cat(seg(0.12, 1.0, 1.1, [(0, "m"), (1, "m")]), seg(0.16, 1.1, 1.0, [(0, "m"), (1, "m")]), gap=0.04),
        "sad": lambda: seg(0.85, 1.05, 0.7, [(0, "m"), (1, "m")], vib=0.02, vibf=5),
        "suspicious": lambda: seg(0.75, 1.0, 1.3, [(0, "m"), (1, "m")], vib=0.0),
        "dizzy": lambda: seg(0.75, 1.1, 0.8, [(0, "u"), (0.5, "a"), (1, "u")], vib=0.12, vibf=4),
    }
    y = table.get(expr, table["neutral"])()
    if expr == "suspicious":   # dip then rise (the 'hmm?')
        n = len(y)
        y = y * 1.0
    if rig == "moth":   # tiny flutter on top
        y = y * (0.75 + 0.25 * np.sin(2 * np.pi * 26 * np.arange(len(y)) / RATE))
    if rig == "tap":   # bubbly
        y = y * (0.8 + 0.2 * np.sin(2 * np.pi * 14 * np.arange(len(y)) / RATE))
    return y


# ------------------------------------------------------------------ instruments + music
def marimba(f: float, dur: float = 0.5) -> np.ndarray:
    t = _t(dur)
    return (osc(f + 0 * t) * env(len(t), 0.002, 6) + 0.35 * osc(3.93 * f + 0 * t) * env(len(t), 0.001, 16) + 0.12 * osc(9.2 * f + 0 * t) * env(len(t), 0.001, 34))


def pluck(f: float, dur: float = 0.6) -> np.ndarray:
    t = _t(dur)
    return sum(osc(f * k + 0 * t) * env(len(t), 0.002, 2.5 + 1.6 * k) / k for k in range(1, 9))


def reed(f: float, dur: float = 0.3) -> np.ndarray:
    t = _t(dur)
    ff = f * (1 + 0.012 * np.sin(2 * np.pi * 5.5 * t)) * (1 - 0.03 * np.exp(-t * 30))
    x = sum(osc(ff * k + 0 * t) * (1 / k if k % 2 else 0.5 / k) for k in range(1, 10))
    return x * np.minimum(1, t / 0.02) * np.minimum(1, (dur - t) / 0.03).clip(0) * 0.5


def tuba(f: float, dur: float = 0.35) -> np.ndarray:
    t = _t(dur)
    x = sum(osc(f * k + 0 * t) * a for k, a in zip(range(1, 7), (1, 0.6, 0.4, 0.25, 0.15, 0.1)))
    return x * np.minimum(1, t / 0.04) * np.minimum(1, (dur - t) / 0.05).clip(0) * 0.5


def pizz(f: float, dur: float = 0.25) -> np.ndarray:
    t = _t(dur)
    return (osc(f + 0 * t) + 0.3 * osc(2 * f + 0 * t)) * env(len(t), 0.002, 14)


def chip(f: float, dur: float = 0.12) -> np.ndarray:
    t = _t(dur)
    x = sum(osc(f * k + 0 * t) / k for k in (1, 3, 5, 7, 9))
    return x * np.minimum(1, (dur - t) / 0.01).clip(0) * 0.45


def glock(f: float, dur: float = 0.8) -> np.ndarray:
    return bell(f, dur, 5) * 0.6


def celesta(f: float, dur: float = 1.2) -> np.ndarray:
    return bell(f, dur, 3) * 0.5


def bass(f: float, dur: float = 0.5) -> np.ndarray:
    t = _t(dur)
    return (osc(f + 0 * t) + 0.25 * osc(2 * f + 0 * t)) * env(len(t), 0.004, 5)


INST = {"marimba": marimba, "pluck": pluck, "reed": reed, "tuba": tuba, "pizz": pizz, "chip": chip, "glock": glock,
        "celesta": celesta, "bass": bass}


def motif(spec: dict) -> np.ndarray:
    beat = spec.get("beat", 0.18)
    notes = spec["notes"]
    sm = _sampler()
    si = SAMPLED_MOTIF.get(spec["inst"])
    if sm and si and sm.available(si):   # the character's little tune on a real instrument
        x = np.zeros(int((len(notes) * beat + 1.5) * RATE))
        for i, m in enumerate(notes):
            if m:
                add_at(x, int(i * beat * RATE), sm.play(si, m, beat * (2.5 if i == len(notes) - 1 else 1.3), 0.9))
        return x
    inst = INST[spec["inst"]]
    x = np.zeros(int((len(notes) * beat + 1.2) * RATE))
    for i, m in enumerate(notes):
        if not m:
            continue
        last = i == len(notes) - 1
        n = inst(mtof(m), beat * (2.5 if last else 1.4))
        s = int(i * beat * RATE)
        add_at(x, s, n)
    return x


def underscore(music: dict, total: float, stops: list[float]) -> np.ndarray:
    bpm, key, prog = music["bpm"], music["key"], music["prog"]
    inst = INST[music["inst"]]
    q = 60 / bpm
    x = np.zeros(int((total + 2) * RATE))
    bar = 0
    t = 0.0
    while t < total:
        chord = prog[bar % len(prog)]
        root = key + chord[0] - 24
        for beat in range(4):
            tb = t + beat * q
            if beat in (0, 2):
                n = bass(mtof(root + (7 if beat == 2 else 0)), q * 1.8) * 0.9
                s = int(tb * RATE)
                add_at(x, s, n)
            if music["inst"] == "pluck":   # strum on 1, 2&, 3, 4& (island-ish, light)
                hits = {0: [0.0], 1: [0.5], 2: [0.0], 3: [0.5]}[beat]
            else:   # celesta: slow arpeggio
                hits = [0.0]
            for h in hits:
                for j, iv in enumerate(chord if music["inst"] == "pluck" else [chord[(bar + beat) % 3]]):
                    n = inst(mtof(key + iv + 12), q * (1.2 if music["inst"] == "pluck" else 2.5)) * (0.35 if music["inst"] == "pluck" else 0.6)
                    s = int((tb + h * q + j * 0.012) * RATE)
                    add_at(x, s, n)
        t += 4 * q
        bar += 1
    x = x[: int(total * RATE)]
    g = np.ones(len(x))
    for st in stops:   # the music stops dead on a take and fades back
        a, b = int(st * RATE), int((st + 1.1) * RATE)
        g[a:b] = 0
        c = int((st + 1.6) * RATE)
        if b < len(g):
            g[b:c] = np.minimum(g[b:c], np.linspace(0, 1, len(g[b:c])))
    fade = int(0.6 * RATE)
    g[-fade:] *= np.linspace(1, 0, fade)
    return x * g


def _sampler():
    try:
        import sampler   # lab/toon/sampler.py (VSCO-2 CE, CC0)
        return sampler
    except Exception:   # noqa: BLE001 - no samples, no scipy: the synthesised instruments are used
        return None


def scored(score: dict, total: float, stops: list[float]) -> np.ndarray | None:
    """The series theme on real instruments (owner 2026-12-13: "work on the tunes"): melody, harmony arpeggios, bass
    on 1 and 3, a sparkle on every other bar; the second time round the sparkle doubles the tune an octave up. The
    music stops dead on every shocked take and comes back (same as the synth underscore). None = samples missing."""
    sm = _sampler()
    parts = {k: score[k] for k in ("melody_inst", "chord_inst", "bass_inst", "sparkle_inst")}
    if not sm or not all(sm.available(v) for v in parts.values()):
        return None
    q = 60 / score["bpm"]
    bars, chords = score["melody"], score["chords"]
    x = np.zeros(int((total + 3) * RATE))
    t, i = 0.0, 0
    while t < total:
        b = i % len(bars)
        loop = i // len(bars)
        ch = chords[b % len(chords)]
        at = t
        for m, beats in bars[b]:
            if m:
                add_at(x, int(at * RATE), sm.play(parts["melody_inst"], m, beats * q * 0.95, 0.85))
                if loop % 2 == 1:
                    add_at(x, int(at * RATE), sm.play(parts["sparkle_inst"], m + 12, beats * q, 0.35))
            at += beats * q
        for k in range(8):   # harmony: eighth-note arpeggio up and down the chord
            n = ch[1:][[0, 1, 2, 1][k % 4]] + 12
            add_at(x, int((t + k * q / 2) * RATE), sm.play(parts["chord_inst"], n, q * 0.9, 0.32 if k % 2 else 0.4))
        for k, off in ((0, 0), (2, 7)):
            add_at(x, int((t + k * q) * RATE), sm.play(parts["bass_inst"], ch[0] + off, q * 1.6, 0.9))
        if b % 2 == 0:
            add_at(x, int(t * RATE), sm.play(parts["sparkle_inst"], ch[1] + 24, q * 2, 0.4))
        t += 4 * q
        i += 1
    x = x[: int(total * RATE)]
    g = np.ones(len(x))
    for st in stops:
        a, b = int(st * RATE), int((st + 1.1) * RATE)
        g[a:b] = 0
        c = int((st + 1.6) * RATE)
        if b < len(g):
            g[b:c] = np.minimum(g[b:c], np.linspace(0, 1, len(g[b:c])))
    fade = int(0.8 * RATE)
    g[-fade:] *= np.linspace(1, 0, fade)
    return x * g


SAMPLED_MOTIF = {"tuba": "tuba", "pluck": "harp", "celesta": "glock", "glock": "glock", "reed": "clarinet",
                 "pizz": "violin_pizz", "bass": "cello_pizz", "marimba": "marimba", "chip": "glock"}


def ambience(kind: str, weather: str, total: float, rng) -> np.ndarray:
    n = int(total * RATE)
    t = np.arange(n) / RATE
    if kind == "waves":
        x = spectral(rng.standard_normal(n), lambda tt, f: (1 / (1 + (f[None, :] / 700) ** 2)) * (0.5 + 0.5 * np.sin(2 * np.pi * tt[:, None] / 5.5) ** 2))
        if weather == "rain":
            x = x * 0.5 + 0.8 * spectral(rng.standard_normal(n), lambda tt, f: ((f[None, :] > 1500) & (f[None, :] < 9000)).astype(float) * np.ones((len(tt), 1)))
        return x
    if kind == "birds":   # daytime outdoors: soft air + a chirp now and then (family / pet series)
        x = 0.25 * spectral(rng.standard_normal(n), lambda tt, f: (1 / (1 + (f[None, :] / 500) ** 2)) * np.ones((len(tt), 1)))
        s = 0.6
        while s < total - 0.5:
            f0 = rng.uniform(2600, 4200)
            for k in range(int(rng.integers(2, 5))):
                d = rng.uniform(0.05, 0.11)
                tt = np.arange(int(d * RATE)) / RATE
                ch = np.sin(2 * np.pi * (f0 * tt + rng.uniform(1500, 3000) * tt * tt / (2 * d))) * np.sin(np.pi * tt / d) ** 2
                add_at(x, int((s + k * 0.13) * RATE), ch * 0.5)
            s += rng.uniform(1.8, 4.0)
        return x
    # night: fridge hum + faint wall-clock ticks
    x = 0.4 * (osc(50.0, total) + 0.5 * osc(100.0, total) + 0.25 * osc(150.0, total)) * (0.8 + 0.2 * np.sin(2 * np.pi * 0.1 * t))
    tk = tick() * 0.6
    for s in np.arange(0.3, total, 1.0):
        i = int(s * RATE)
        add_at(x, i, tk * 3)
    return x


# ------------------------------------------------------------------ mix
LEVEL = {  # dB before the loudness pass
    "bed": -21, "ambience": -33, "motif": -13, "grunt": -9, "say": -4, "step": -24, "flap": -22, "stab": -10, "sfx": -11,
    "drip": -15, "whoosh": -18, "thud": -12, "boing": -13, "pop": -16, "twinkle": -20, "click": -14,
}


def _db(x: float) -> float:
    return 10 ** (x / 20)


# ------------------------------------------------------------------ recorded character sounds (sound kit)
# kit_voice type -> expression -> kit slots (tried in order; the first one present is used). Expressions with no
# entry stay silent for that character (a dog does not 'hmm'); missing kits fall back to the synthesised grunt.
KIT_VOICES = {
    "boy": {"happy": ["boy_laugh"], "shocked": ["boy_gasp"], "scared": ["boy_gasp"], "angry": ["boy_hey"], "determined": ["boy_hey"],
            "sad": ["boy_aww"], "smug": ["boy_laugh"], "dizzy": ["boy_aww"]},
    "bigkid": {"happy": ["kid_taunt", "boy_laugh"], "smug": ["kid_taunt", "boy_laugh"], "shocked": ["boy_gasp"], "scared": ["boy_gasp"],
               "angry": ["boy_hey"], "determined": ["boy_hey"], "sad": ["boy_aww"], "dizzy": ["boy_aww"]},
    "girl": {"happy": ["girl_giggle", "girl_cheer"], "shocked": ["girl_gasp"], "scared": ["girl_gasp"], "sad": ["girl_cry"],
             "smug": ["girl_giggle"], "angry": ["girl_gasp"], "determined": ["girl_cheer"]},
    "man": {"happy": ["man_laugh"], "shocked": ["man_gasp"], "scared": ["man_gasp"], "suspicious": ["man_hmm"], "smug": ["man_laugh"],
            "sleepy": ["oldman_snore", "oldman_yawn"], "angry": ["man_hmm"]},
    "woman": {"happy": ["woman_laugh"], "shocked": ["woman_gasp"], "scared": ["woman_gasp"], "smug": ["woman_laugh"]},
    "oldman": {"happy": ["oldman_chuckle"], "smug": ["oldman_chuckle"], "sleepy": ["oldman_snore", "oldman_yawn"],
               "shocked": ["man_gasp"], "scared": ["man_gasp"], "suspicious": ["man_hmm"]},
    "dog": {"happy": ["dog_bark_happy", "dog_pant"], "shocked": ["dog_bark_alert"], "angry": ["dog_growl", "dog_bark_alert"],
            "determined": ["dog_bark_alert"], "sad": ["dog_whine"], "scared": ["dog_whine"], "suspicious": ["dog_sniff"],
            "smug": ["dog_pant"], "dizzy": ["dog_whine"], "neutral": ["dog_pant"]},
    "cat": {"happy": ["cat_purr", "cat_meow"], "neutral": ["cat_meow"], "smug": ["cat_meow_annoyed", "cat_purr"],
            "angry": ["cat_hiss"], "shocked": ["cat_hiss"], "scared": ["cat_hiss"], "suspicious": ["cat_meow_annoyed"],
            "sad": ["cat_meow"], "sleepy": ["cat_purr"], "determined": ["cat_meow_annoyed"]},
}
KIT_SFX = {"splash": "splash", "smash": "smash_ceramic", "hiss": "hose_spray"}


def kit_dir(series_key: str) -> Path | None:
    import os
    root = os.environ.get("TOON_KIT")
    if not root:
        return None
    for cand in (Path(root) / "kits" / series_key, Path(root) / series_key):
        if cand.is_dir():
            return cand
    return None


def kit_clip(series_key: str, slot: str) -> np.ndarray | None:
    d = kit_dir(series_key)
    if not d or not (d / f"{slot}.wav").exists():
        return None
    y, sr = sf.read(str(d / f"{slot}.wav"), always_2d=True, dtype="float64")
    y = y.mean(axis=1)
    if sr != RATE:
        y = np.interp(np.linspace(0, len(y) - 1, int(len(y) * RATE / sr)), np.arange(len(y)), y)
    return y


def kit_voice(series: dict, actor: str, expr: str, rng) -> np.ndarray | None:
    c = series["cast"].get(actor, {})
    kind = c.get("kit_voice") or {"dog": "dog", "cat": "cat"}.get(c.get("rig", ""))
    if not kind or kind not in KIT_VOICES:
        return None
    for slot in KIT_VOICES[kind].get(expr, []):
        y = kit_clip(series["key"], slot)
        if y is not None:
            shift = c.get("kit_pitch", 1.0)   # the same recording a touch higher/lower per character (two kids, one kit)
            if abs(shift - 1) > 1e-3:
                y = np.interp(np.arange(0, len(y) - 1, shift), np.arange(len(y)), y)
            return y
    return np.zeros(1) if kit_dir(series["key"]) else None   # kit present, no fitting sound: silence beats a synth grunt


def render_cue(c: dict, series: dict, rng) -> tuple[np.ndarray, str]:
    k = c["kind"]
    cast = series["cast"]
    a = c.get("actor")
    rig = cast[a]["rig"] if a in cast else ""
    if k == "say":
        v = engine.VOICED.get((a, c["line"]))
        return (sf.read(v["wav"])[0] if v else np.zeros(1)), "say"
    if k == "grunt":
        kv = kit_voice(series, a, c.get("expr", "neutral"), rng) if a in cast else None
        if kv is not None:
            return kv, "grunt"
        return grunt(c.get("expr", "neutral"), cast[a]["voice"], rig, rng, c.get("dur", 1.0)), "grunt"
    if k in KIT_SFX:
        y = kit_clip(series["key"], KIT_SFX[k])
        if y is not None:
            return y, k if k in LEVEL else "sfx"
    if k == "motif":
        return motif(cast[a]["motif"]), "motif"
    if k == "step":
        return step(rig, c.get("gait", "walk"), rng), "step"
    if k == "flap":
        return flap(rng), "flap"
    if k == "boing" or k == "spring":
        return boing(170 if rig in ("gull", "kettle") else 240), "boing"
    if k == "thud":
        return thud(c.get("soft", False)), "thud"
    table = {
        "slide_up": lambda: slide(True), "slide_down": lambda: slide(False), "pop": pop, "crash": lambda: crash(rng),
        "smash": lambda: smash(rng), "splash": lambda: splash(rng), "drip": drip, "whoosh": lambda: whoosh(rng, c.get("dur", 0.3)),
        "ding": lambda: bell(1320, 1.2, 3), "squeak": squeak, "hiss": lambda: hiss(rng), "click": click,
        "clank": lambda: metal([400, 630, 1050, 1690], 0.5, 9, rng), "tick": tick, "gulp": gulp, "munch": lambda: munch(rng),
        "rattle": lambda: rattle(rng), "kettle_whistle": lambda: whistle(c.get("dur", 1.2), rng), "alarm": alarm,
        "record_scratch": lambda: scratch(rng), "dun_dun": dun_dun, "rimshot": lambda: rimshot(rng), "snore": lambda: snore(rng),
        "toast_pop": lambda: np.concatenate([boing(330, 0.25), metal([2100, 3300], 0.25, 18, rng)]), "squawk": lambda: grunt("angry", cast.get("gull", {"voice": {"f0": 175, "formant": 1.05, "rough": 0.35}})["voice"], "gull", rng),
        "bonk": bonk, "stab": stab, "zoom_hit": zoom_hit, "twinkle": twinkle, "chase_sting": chase_sting,
    }
    fn = table.get(k)
    if fn is None:
        return np.zeros(1), "sfx"
    bus = k if k in LEVEL else "sfx"
    return fn(), bus


def build(cues: list[dict], series: dict, weather: str, total: float, out_wav: Path, seed: int = 0, set_key: str | None = None,
          mutes: list | None = None) -> dict:
    rng = np.random.default_rng(seed)
    n = int(total * RATE)
    stops = [c["t"] for c in cues if c["kind"] == "stab"]
    mix = np.zeros(n + RATE)
    bed = scored(series["score"], total, stops) if series.get("score") else None
    if bed is None:
        bed = underscore(series["music"], total, stops)
    if mutes:   # the music stops dead for a freeze frame, a time card or an awkward beat
        gate = np.ones(len(bed))
        for t0, t1 in mutes:
            gate[int(t0 * RATE):int(t1 * RATE)] = 0
        r = RATE // 60
        bed = bed * np.convolve(gate, np.ones(r) / r, mode="same")
    mix[: len(bed)] += norm(bed) * _db(LEVEL["bed"])
    amb = None
    bed_slot = series.get("sets", {}).get(set_key or "", {}).get("kit_bed")
    if bed_slot:
        y = kit_clip(series["key"], bed_slot)
        if y is not None and len(y):
            amb = np.tile(y, int(np.ceil(n / len(y))) + 1)[:n]
    if amb is None:
        amb = ambience(series["music"].get("ambience", ""), weather, total, rng)
    mix[: len(amb)] += norm(amb) * _db(LEVEL["ambience"])
    duck = np.ones(n + RATE)
    talk = np.zeros(n + RATE)
    voices_at = []
    used = {}
    for c in cues:
        if c["t"] >= total:
            continue
        y, bus = render_cue(c, series, rng)
        y = norm(y) * _db(LEVEL.get(bus, LEVEL["sfx"]))
        s = int(c["t"] * RATE)
        e = min(len(mix), s + len(y))
        (talk if bus == "say" else mix)[s:e] += y[: e - s]   # speech on its own track, so everything else can dip under it
        used[bus] = used.get(bus, 0) + 1
        if bus == "say":
            voices_at.append((s, e, 0.2))
    for s, e, lv in voices_at:   # music and effects dip ~14 dB under speech (2026-12-13: the duck was computed, never applied)
        duck[max(0, s - RATE // 12):e + RATE // 12] = lv
    ramp = RATE // 10
    duck = np.convolve(duck, np.ones(ramp) / ramp, mode="same")
    mix = (mix * duck + talk)[:n]
    peak = np.max(np.abs(mix)) or 1
    mix = mix / peak * 0.7
    raw, flat = out_wav.with_suffix(".raw.wav"), out_wav.with_suffix(".flat.wav")
    sf.write(raw, mix.astype(np.float32), RATE)
    # tame the peaks first: with a few loud hits loudnorm cannot reach -14 LUFS (run 49250983185: -16)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af", "acompressor=threshold=-20dB:ratio=2.5:attack=5:release=150:makeup=1.6,"
                    "alimiter=limit=0.6:attack=3:release=60:level=disabled", "-ar", str(RATE), str(flat)], check=True)
    js = normalise(flat, out_wav)
    raw.unlink(missing_ok=True)
    flat.unlink(missing_ok=True)
    return {"seconds": round(total, 2), "cues": used, "lufs_in": js.get("input_i"), **loudness(out_wav)}


def normalise(flat: Path, out_wav: Path) -> dict:
    """two-pass loudnorm to -14 LUFS; when that stops short (ballhog 2026-12-17: input -22.9 LUFS came out at -15.6 and
    the -14 gate failed), lift the mix by the missing gain with a look-ahead peak limiter instead"""
    js = loudnorm(flat, out_wav)
    st = loudness(out_wav)
    if abs(st["lufs"] + 14) > 1.0:
        lift, first = out_wav.with_suffix(".lift.wav"), out_wav.with_suffix(".norm.wav")
        first.write_bytes(out_wav.read_bytes())
        # House Rules 2026-12-18 stayed at -15.5: the lifted raw mix peaked too high and was thrown away. The loudnorm
        # output (peaks already tamed) and a lower ceiling are tried too, until one is on target
        for src, ceiling in ((flat, -2.2), (first, -2.2), (flat, -3.2), (first, -3.2)):
            if abs(st["lufs"] + 14) <= 0.5:
                break
            try:
                st2 = lift_to(src, lift, -14.0, ceiling)
                if st2["true_peak"] <= -1.0 and abs(st2["lufs"] + 14) < abs(st["lufs"] + 14):
                    lift.replace(out_wav)
                    st = st2
            except Exception as e:   # noqa: BLE001 - keep the loudnorm result (the build gate reports it)
                print("lift failed:", e)
        lift.unlink(missing_ok=True)
        first.unlink(missing_ok=True)
    return js


def lift_to(src: Path, dst: Path, target: float = -14.0, ceiling_db: float = -2.2) -> dict:
    """gain to the target loudness, every peak held under the ceiling by a 6 ms look-ahead limiter (numpy only)"""
    y0, sr = sf.read(str(src), dtype="float32", always_2d=True)
    gain_db = target - loudness(src)["lufs"]
    st = {}
    for _ in range(3):           # limiting takes a little loudness back: measure and top up
        y = y0 * 10 ** (gain_db / 20)
        blk = max(1, sr // 1000)                       # 1 ms blocks: peak per block, spread 6 ms either side
        a = np.abs(y).max(axis=1)
        a = np.pad(a, (0, (-len(a)) % blk)).reshape(-1, blk).max(axis=1)
        pk = np.pad(a, (6, 6), mode="edge")
        pk = np.max([pk[i:i + len(a)] for i in range(13)], axis=0)
        g = np.minimum(1.0, 10 ** (ceiling_db / 20) / np.maximum(pk, 1e-9))
        g = np.minimum(g, np.convolve(np.pad(g, (3, 3), mode="edge"), np.ones(7) / 7, mode="valid"))   # smooth, never above
        g = np.interp(np.arange(len(y)) / blk, np.arange(len(g)) + 0.5, g)
        y = np.clip(y * g[:, None], -1, 1)
        sf.write(str(dst), y, sr)
        st = loudness(dst)
        if abs(st["lufs"] - target) <= 0.3:
            break
        gain_db += target - st["lufs"]
    return st


def loudnorm(src: Path, dst: Path) -> dict:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(src), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    js = json.loads(re.findall(r"\{[^{}]*\}", p.stderr)[-1])
    flt = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={js['input_i']}:measured_TP={js['input_tp']}"
           f":measured_LRA={js['input_lra']}:measured_thresh={js['input_thresh']}:offset={js['target_offset']}:linear=true")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af", flt, "-ar", str(RATE), str(dst)], check=True)
    return js


def loudness(path: Path) -> dict:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "loudnorm=I=-14:TP=-1.5:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    js = json.loads(re.findall(r"\{[^{}]*\}", p.stderr)[-1])
    return {"lufs": float(js["input_i"]), "true_peak": float(js["input_tp"])}
