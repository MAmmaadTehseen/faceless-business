"""lab/toon/sampler.py: real recorded instruments for the cartoon music (owner 2026-12-13: "work on the tunes").

The notes come from VSCO-2 Community Edition (CC0-1.0, https://github.com/sgossner/VSCO-2-CE): lab/toon/vsco.json lists
the files per instrument (one velocity, one round-robin per sampled note). They are downloaded once per runner into
TOON_SAMPLES_DIR (default lab/out/vsco, cached by the workflow). play() takes the nearest sampled note and repitches it.
Nothing here runs a model; with no samples available the caller falls back to the synthesised instruments.

  python lab/toon/sampler.py --fetch        # download every listed file (GitHub Actions only)
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
import urllib.request
from functools import lru_cache
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

HERE = Path(__file__).resolve().parent
RATE = 48000
SPEC = json.loads((HERE / "vsco.json").read_text())
PC = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8,
      "A": 9, "A#": 10, "Bb": 10, "B": 11}


def root() -> Path:
    return Path(os.environ.get("TOON_SAMPLES_DIR") or (HERE.parent / "out" / "vsco"))


def note_of(path: str) -> int | None:
    m = re.search(r"_([A-G][#b]?)(-?\d)(?=[_.])", Path(path).name)
    if not m:
        return None
    return 12 * (int(m.group(2)) + 1) + PC[m.group(1)]


def fetch(names: list[str] | None = None) -> int:
    got = 0
    for inst, files in SPEC["instruments"].items():
        if names and inst not in names:
            continue
        for p in files:
            dst = root() / p
            if dst.exists() and dst.stat().st_size > 1000:
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            url = f"https://raw.githubusercontent.com/sgossner/VSCO-2-CE/{SPEC['commit']}/{urllib.parse.quote(p)}"
            with urllib.request.urlopen(url, timeout=60) as r:
                dst.write_bytes(r.read())
            got += 1
    return got


def available(inst: str) -> bool:
    files = SPEC["instruments"].get(inst) or []
    return bool(files) and all((root() / p).exists() for p in files)


@lru_cache(maxsize=None)
def _bank(inst: str) -> list[tuple[int, np.ndarray]]:
    out = []
    for p in SPEC["instruments"][inst]:
        n = note_of(p)
        if n is None:
            continue
        y, sr = sf.read(str(root() / p), always_2d=True, dtype="float64")
        y = y.mean(axis=1)
        if sr != RATE:
            y = resample_poly(y, RATE, sr)
        k = np.argmax(np.abs(y) > 0.02 * np.max(np.abs(y)))   # cut the silence before the attack
        y = y[max(0, k - 48):]
        out.append((n, y / (np.max(np.abs(y)) or 1)))
    out.sort(key=lambda x: x[0])
    return out


@lru_cache(maxsize=4096)
def _note(inst: str, midi: int, dur_ms: int) -> np.ndarray:
    bank = _bank(inst)
    n0, y = min(bank, key=lambda b: (abs(b[0] - midi), b[0] < midi))
    ratio = 2 ** ((midi - n0) / 12)
    if abs(ratio - 1) > 1e-3:   # repitch: play the sample faster (higher) or slower (lower)
        up, down = int(round(1000 / ratio)), 1000
        y = resample_poly(y, up, down)
    n = int(dur_ms / 1000 * RATE)
    if len(y) > n:
        rel = min(int(0.12 * RATE), len(y) - n)
        y = y[: n + rel].copy()
        y[n:] *= np.linspace(1, 0, rel)
    return y


def play(inst: str, midi: int, dur: float, vel: float = 0.8) -> np.ndarray:
    """one note: the nearest sampled pitch repitched, held at most `dur` s (plus a short release), scaled by vel"""
    return _note(inst, int(midi), int(max(0.05, dur) * 1000)) * vel


if __name__ == "__main__":
    if "--fetch" in sys.argv:
        print(f"vsco: fetched {fetch()} files into {root()}")
        print({k: available(k) for k in SPEC["instruments"]})
