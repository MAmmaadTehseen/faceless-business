"""lab/explain3d/soundkit.py (copied from claude/explain-acting lab/explain/soundkit.py; reads the vendored .ogg kits): the per-channel SOUND KITS (sound sprint, branch claude/sound-sprint, lab/sound/kit.py) under
the acting Shorts (round 4, 2026-12-11).

A kit directory holds kits/<channel>/{bed_*,transition_*,hit_*,foley_*}.wav + kit.json (status ok/weak, sources and
licences: earshot renders or Openverse CC0/PDM). track() replaces the synthesised SFX of lab/kit/audio.sfx_track:
  - one ambience bed looped under the whole Short (beds are normalised to -30 LUFS; +6 dB here, then ducked under speech)
  - every scene cut gets a kit transition (cycled), every card reveal a kit hit
  - scene foley (keyboard for typing, footsteps for walking, birds in a courtyard, ...) when the kit has it
Channels with strict natural sound (islamheritage): no synthesised sound at all, only the kit's natural recordings.
When no kit is found the synthesised SFX are used unchanged.
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
import soundfile as sf

RATE = 48000
STRICT_NATURAL = {"islamheritage"}


def is_recording(e: dict) -> bool:
    """A kit entry that is a real recording with a named source page and licence. Tool-made (earshot) and synthesised effects
    are not; "recording" is set by hand after reading the source page (2026-12-13)."""
    s = e.get("source") or {}
    return (s.get("recording") is True and s.get("source") != "earshot" and bool(s.get("recording_note"))
            and str(s.get("landing_url") or "").startswith("https://") and str(s.get("licence") or "").lower() in ("cc0", "pdm"))

# foley name keyword -> scene actions/sets it fits
FOLEY_FOR = {"keyboard": ({"type"}, set()), "steps": ({"walk", "run", "carry"}, set()), "quill": ({"write"}, set()),
             "page": ({"read"}, {"library"}), "birds": (set(), {"courtyard", "nature", "river"}), "market": (set(), {"street", "oldstreet", "market", "paris"}),
             "murmur": (set(), {"street", "station", "oldstreet", "hall", "market", "paris", "cafe", "bakery"}), "gears": ({"work"}, {"factory", "workshop", "studio", "tabletop"}), "faucet": ({"flush"}, {"kitchen", "bathroom"}), "bee": (set(), {"nature", "comb"}), "rocket": (set(), {"space"}),
             "radio": (set(), {"control"}), "switch": (set(), {"control"}), "brook": (set(), {"nature"}), "waterwheel": (set(), {"river"}), "tick": (set(), set())}


def kit_dir(channel: str) -> Path | None:
    root = os.environ.get("EXPLAIN_SOUNDKIT")
    if not root:
        return None
    for cand in (Path(root) / "kits" / channel, Path(root) / channel):
        if (cand / "kit.json").exists():
            return cand
    return None


USED: set[str] = set()      # every kit file mixed into this Short (meta3d.json sound_files)


@lru_cache(maxsize=None)
def _load(path: str) -> np.ndarray:
    USED.add(Path(path).name)
    y, sr = sf.read(path, always_2d=True, dtype="float32")
    y = y.mean(axis=1)
    if sr != RATE:
        from scipy.signal import resample_poly
        y = resample_poly(y, RATE, sr).astype(np.float32)
    return y


def _slots(d: Path, strict: bool = False) -> dict[str, list[Path]]:
    entries = json.loads((d / "kit.json").read_text())
    out: dict[str, list[Path]] = {"bed": [], "transition": [], "hit": [], "foley": []}
    for e in entries:
        if e.get("status") not in ("ok", "weak") or (strict and not is_recording(e)):
            continue
        p = d / Path(e.get("file", "")).name
        if not p.exists():
            p = p.with_suffix(".ogg")      # vendored as Ogg Vorbis (lab/explain3d/vendor_sound.py)
        if p.exists() and e.get("role") in out:
            out[e["role"]].append(p)
    return out


def _db(x: float) -> float:
    return 10 ** (x / 20)


def _place(buf: np.ndarray, y: np.ndarray, t: float, gain: float, peak_align: bool = False) -> None:
    off = int(np.argmax(np.abs(y))) if peak_align else 0
    s = max(0, int(t * RATE) - off)
    e = min(len(buf), s + len(y))
    if e > s:
        buf[s:e] += y[: e - s] * gain


def track(cues: list[dict], total: float, channel: str, synth) -> np.ndarray:
    """cues: the schedule's cue list (+ {kind: scene, t, actions, sets} entries). synth = the original audio.sfx_track."""
    d = kit_dir(channel)
    strict = channel in STRICT_NATURAL
    if d is None:   # no kit: synthesised SFX, except strict-natural channels, which then get no effects at all
        base = [c for c in cues if c["kind"] in ("tick", "blip", "whoosh", "sweep", "hit", "chime", "rewind")]
        return np.zeros(int(total * RATE), np.float32) if strict else synth(base, total)
    sl = _slots(d, strict)
    n = int(total * RATE)
    buf = np.zeros(n + RATE, np.float32)
    if sl["bed"]:   # one bed for the whole Short (looped, 0.5 s fades)
        wet = any("river" in (c.get("sets") or []) for c in cues)      # a scene by a river gets the river recording
        bed = _load(str(next((p for p in sl["bed"] if wet and "water" in p.stem), sl["bed"][0])))
        reps = int(np.ceil(n / max(1, len(bed)))) + 1
        b = np.tile(bed, reps)[:n].copy()
        k = int(0.5 * RATE)
        b[:k] *= np.linspace(0, 1, k, dtype=np.float32)
        b[-k:] *= np.linspace(1, 0, k, dtype=np.float32)
        buf[:n] += b * _db(6.0)
    ti = hi = 0
    used_foley: set[str] = set()
    for c in cues:
        kind = c["kind"]
        if kind in ("whoosh", "sweep") and sl["transition"]:
            y = _load(str(sl["transition"][ti % len(sl["transition"])]))[: int(1.6 * RATE)]
            ti += 1
            _place(buf, y, c["t"], _db(-4.0), peak_align=True)
        elif kind == "hit" and sl["hit"]:
            y = _load(str(sl["hit"][hi % len(sl["hit"])]))[: int(1.5 * RATE)]
            hi += 1
            _place(buf, y, c["t"], _db(-5.0))
        elif kind == "scene" and sl["foley"]:
            acts, sets = set(c.get("actions") or []), set(c.get("sets") or [])
            for p in sl["foley"]:
                key = next((k for k in FOLEY_FOR if k in p.stem), None)
                if not key:
                    continue
                fa, fs = FOLEY_FOR[key]
                if (acts & fa or sets & fs) and (p.stem, c["t"]) not in used_foley:
                    y = _load(str(p))[: int(min(c.get("dur", 3.0), 5.0) * RATE)].copy()
                    k = min(len(y) // 2, int(0.3 * RATE))
                    if k:
                        y[-k:] *= np.linspace(1, 0, k, dtype=np.float32)
                    _place(buf, y, c["t"] + 0.1, _db(-10.0))
                    used_foley.add((p.stem, c["t"]))
                    break
        elif not strict and kind in ("tick", "chime"):
            buf[:n] += synth([c], total)[:n]
    return buf[:n]
