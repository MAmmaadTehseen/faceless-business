"""lab/sound/kit.py: build a per-channel SOUND KIT for the animated Shorts (sound sprint, 2026-12-11).

Runs on GitHub Actions only (sound-sprint.yml); it needs earshot with its `listen` extra (CPU torch, two
listening models of ~1.1 GB). Nothing is posted, no database is touched.

For every slot of lab/sound/kits.json (per channel: 3 transitions, 2 reveal hits, 2 ambience beds, 2-3 topic
foley) the candidates are tried in order:
  - {"earshot": "<request in words>"}: rendered by earshot (MIT; everything it renders belongs to whoever rendered
    it, free for any use incl. commercial, no credit; its learned sounds come from CC0/public-domain recordings).
    A request earshot answers with "earshot makes no ..." (it lacks the thing) is rejected.
  - {"openverse": "<query>"}: Openverse audio search limited to license=cc0,pdm (every result re-checked); the best
    moment is located with earshot `find`, trimmed, and the item's title/creator/url/licence is recorded.
Each rendered candidate is normalised (beds -30 LUFS integrated, loopable, 48 kHz; one-shots -18 LUFS momentary
max with a -3 dBFS true-peak ceiling) and then LISTENED to: earshot `match` (z score against the slot's
description) and `describe` (tags + AudioSet labels). A candidate passes at z >= keep_z; otherwise the best one
at z >= weak_z is kept and flagged weak; below that the slot is dropped. Channels with strict_no_music (Islam
Heritage) also reject anything AudioSet hears as music, an instrument, singing, a bell or a chime.

Outputs (--out): kits/<channel>/<slot>.wav, manifest.json (sources + licences), demos/<channel>_demo.{wav,mp3}
(20 s: bed + 3 transitions + 2 hits on a fixed timeline, no voice), report.json + report.md (the "ears" report).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

import numpy as np
import pyloudnorm as pyln
import requests
import soundfile as sf
from scipy.signal import resample_poly

RATE = 48000
HERE = Path(__file__).resolve().parent
EARSHOT_REPO = "https://github.com/Leonxlnx/earshot"
EARSHOT_LICENCE = ("earshot is MIT (Leon Lin, 2026). README 'Licence': everything earshot renders belongs to whoever "
                   "rendered it: free for any use, commercial too, without credit. Learned sounds come from recordings "
                   "in the public domain (BigSoundBank, Kenney, VCSL, VSCO-2 CE, Karoryfer, CC0 Freesound uploads), "
                   "credited in earshot/data/*/CREDITS.md.")
OPENVERSE = "https://api.openverse.org/v1/audio/"
UA = {"User-Agent": "sound-kit-builder/0.1 (lab script; low volume)"}
OK_LICENCES = {"cc0", "pdm"}
MUSIC_WORDS = ("music", "musical", "instrument", "singing", "choir", "bell", "chime", "synthesizer", "drum", "gong",
               "chant", "mantra", "humming", "vocal", "piano", "guitar", "organ", "flute", "orchestra", "song",
               "a capella", "harmonic", "tuning fork", "plucked", "bowed")
# a one-shot cut from a long Openverse recording is at most this long
MAX_CUT = {"transition": 2.5, "hit": 3.0, "foley": 6.0, "voice": 2.2}   # voice: a character sound (laugh, bark, gasp)

_API = None


def api():
    global _API
    if _API is None:
        from earshot import api as a
        _API = a
    return _API


# ------------------------------------------------------------------ audio helpers
def load(path: Path) -> np.ndarray:
    y, sr = sf.read(str(path), always_2d=True, dtype="float64")
    if sr != RATE:
        y = resample_poly(y, RATE, sr, axis=0)
    if y.shape[1] == 1:
        y = np.repeat(y, 2, axis=1)
    return y[:, :2]


def write(path: Path, y: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), y.astype(np.float32), RATE, subtype="PCM_24")


def db(x: float) -> float:
    return 20 * np.log10(max(x, 1e-12))


def true_peak_db(y: np.ndarray) -> float:
    up = resample_poly(y, 4, 1, axis=0)
    return round(db(float(np.abs(up).max())), 2)


_METER = pyln.Meter(RATE, block_size=0.4)


def integrated_lufs(y: np.ndarray) -> float:
    if len(y) < int(0.45 * RATE):
        y = np.concatenate([y, np.zeros((int(0.45 * RATE) - len(y), 2))])
    v = _METER.integrated_loudness(y)
    return round(float(v), 2) if np.isfinite(v) else -99.0


def momentary_max_lufs(y: np.ndarray) -> float:
    win, hop = int(0.4 * RATE), int(0.1 * RATE)
    if len(y) < win:
        y = np.concatenate([y, np.zeros((win - len(y), 2))])
    best = -99.0
    for s in range(0, len(y) - win + 1, hop):
        v = _METER.integrated_loudness(y[s:s + win])
        if np.isfinite(v):
            best = max(best, float(v))
    return round(best, 2)


def peak_time(y: np.ndarray) -> float:
    m = np.abs(y).max(axis=1)
    w = int(0.01 * RATE)
    env = np.convolve(m ** 2, np.ones(w) / w, "same")
    return round(float(np.argmax(env)) / RATE, 3)


def fade(y: np.ndarray, fin: float = 0.005, fout: float = 0.03) -> np.ndarray:
    y = y.copy()
    a, b = min(len(y), int(fin * RATE)), min(len(y), int(fout * RATE))
    if a:
        y[:a] *= np.linspace(0, 1, a)[:, None]
    if b:
        y[-b:] *= np.linspace(1, 0, b)[:, None]
    return y


def trim_silence(y: np.ndarray, floor_db: float = -60.0) -> np.ndarray:
    m = np.abs(y).max(axis=1)
    loud = np.nonzero(m > 10 ** (floor_db / 20) * max(m.max(), 1e-9))[0]
    if not len(loud):
        return y
    s = max(0, loud[0] - int(0.005 * RATE))
    e = min(len(y), loud[-1] + int(0.05 * RATE))
    return y[s:e]


def loopify(y: np.ndarray, xf: float = 2.0) -> np.ndarray:
    """Equal-power crossfade of the tail into the head: the result loops without a seam."""
    n = int(xf * RATE)
    if len(y) <= 3 * n:
        return y
    t = np.linspace(0, np.pi / 2, n)[:, None]
    out = y[:len(y) - n].copy()
    out[:n] = y[len(y) - n:] * np.cos(t) + y[:n] * np.sin(t)
    return out


def seam_jump(y: np.ndarray) -> float:
    """dB of the sample step across the loop point, relative to the bed's RMS (lower is smoother)."""
    rms = float(np.sqrt((y ** 2).mean())) or 1e-9
    return round(db(float(np.abs(y[0] - y[-1]).max()) / rms), 1)


def normalise(y: np.ndarray, role: str, lv: dict) -> tuple[np.ndarray, dict]:
    if role == "bed":
        g = lv["bed_lufs"] - integrated_lufs(y)
        y = y * 10 ** (g / 20)
        tp = true_peak_db(y)
        if tp > lv["bed_peak_db"]:
            y = y * 10 ** ((lv["bed_peak_db"] - tp) / 20)
    else:
        g = lv["oneshot_mlufs"] - momentary_max_lufs(y)
        y = y * 10 ** (g / 20)
        tp = true_peak_db(y)
        if tp > lv["oneshot_peak_db"]:
            y = y * 10 ** ((lv["oneshot_peak_db"] - tp) / 20)
    return y, {"lufs_i": integrated_lufs(y), "lufs_m_max": momentary_max_lufs(y), "true_peak_db": true_peak_db(y),
               "seconds": round(len(y) / RATE, 3), "peak_at_s": peak_time(y)}


def ffmpeg_to_wav(src: Path, dst: Path) -> None:
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-ar", str(RATE), "-ac", "2", str(dst)], check=True)


# ------------------------------------------------------------------ sources
def from_earshot(cand: dict, slot: dict, work: Path, bed_s: int) -> tuple[np.ndarray, dict]:
    want = cand["earshot"]
    out = work / "earshot.wav"
    kw = {}
    if slot["role"] == "bed":
        kw["dur"] = cand.get("dur", bed_s)
    elif cand.get("dur"):
        kw["dur"] = cand["dur"]
    if cand.get("sound"):
        kw["sound"] = cand["sound"]
    res = api().make(want, str(out), seed=int(cand.get("seed", 0)), **kw)
    summ = res.get("summary", "")
    take = (res.get("takes") or [{}])[0]
    info = {"source": "earshot", "request": want, "design": res.get("sound"), "also": res.get("also"),
            "earshot_summary": summ, "loop": bool(take.get("loop")), "licence": EARSHOT_LICENCE,
            "licence_short": "earshot render (MIT tool; output free for any use, no credit; public-domain-derived)"}
    if "earshot makes no " in summ:
        m = re.search(r"earshot makes no ([^;\n]+)", summ)
        raise LookupError(f"earshot lacks it: makes no {m.group(1) if m else '?'} (nearest {res.get('sound')})")
    seed = int(cand.get("seed", 0))
    if USED_DESIGNS.get(res.get("sound")):     # another slot/channel already has this design: a different take
        seed = USED_DESIGNS[res["sound"]]
        kw.pop("sound", None)
        api().make(want, str(out), sound=res["sound"], seed=seed, **kw)
    info["seed"] = seed
    y = load(out)
    if slot["role"] == "bed" and not info["loop"]:
        y = loopify(y)
        info["looped_by"] = "kit.py crossfade 2 s"
    return y, info


_LAST_OV = [0.0]
# channels must sound distinct: an Openverse recording is used once; an earshot design used again gets another take
USED_OPENVERSE: set = set()
USED_DESIGNS: dict = {}


def openverse_search(q: str) -> list[dict]:
    for attempt in range(4):
        wait = 3.0 - (time.time() - _LAST_OV[0])
        if wait > 0:
            time.sleep(wait)
        _LAST_OV[0] = time.time()
        r = requests.get(OPENVERSE, params={"q": q, "license": "cc0,pdm", "mature": "false", "page_size": 20},
                         headers=UA, timeout=30)
        if r.status_code in (403, 429) or r.status_code >= 500:   # throttled or a server hiccup: back off
            time.sleep(20 * (attempt + 1))
            continue
        r.raise_for_status()
        return r.json().get("results", [])
    raise RuntimeError("Openverse throttled or failing (403/429/5xx) after retries")


def openverse_items(q: str, role: str, bed_s: int) -> list[dict]:
    out = []
    for it in openverse_search(q):
        lic = (it.get("license") or "").lower()
        if lic not in OK_LICENCES:          # never trust the filter alone
            continue
        if (it.get("category") or "") == "music" or (it.get("source") or "") in ("jamendo", "ccmixter"):
            continue
        d = (it.get("duration") or 0) / 1000
        if role == "bed" and d and d < 20:
            continue
        if d and d > 600:
            continue
        if not it.get("url") or it.get("id") in USED_OPENVERSE:   # each recording in one kit slot only
            continue
        out.append(it)
    if role == "bed":   # longer recordings first for beds (a 30 s window inside)
        out.sort(key=lambda it: -min(it.get("duration") or 0, 120000))
    return out[:3]


def from_openverse_item(it: dict, slot: dict, work: Path, bed_s: int) -> tuple[np.ndarray, dict]:
    raw = work / ("ov_raw" + Path(it["url"].split("?")[0]).suffix)
    with requests.get(it["url"], headers=UA, timeout=60, stream=True) as r:
        r.raise_for_status()
        with open(raw, "wb") as f:
            for chunk in r.iter_content(1 << 16):
                f.write(chunk)
                if f.tell() > 60 * 2 ** 20:
                    raise RuntimeError("file over 60 MB")
    wav = work / "ov.wav"
    ffmpeg_to_wav(raw, wav)
    y = load(wav)
    dur = len(y) / RATE
    trim = None
    if slot["role"] == "bed":
        need = bed_s + 2
        if dur > need + 1:
            fr = api().find(str(wav), slot["verify"], top=1, kind="texture")
            seg = (fr.get("segments") or [None])[0]
            mid = (seg["start"] + seg["end"]) / 2 if seg else dur / 2
            s = float(np.clip(mid - need / 2, 0, dur - need))
            trim = [round(s, 3), round(s + need, 3)]
            y = y[int(s * RATE):int((s + need) * RATE)]
        y = loopify(fade(y, 0.0, 0.0))
    else:
        fr = api().find(str(wav), slot["verify"], top=1)
        seg = (fr.get("segments") or [None])[0]
        if seg:
            s, e = max(0.0, seg["start"] - 0.01), min(dur, seg["end"] + 0.08)
            cap = MAX_CUT[slot["role"]]
            if e - s > cap:   # keep the loudest part
                pk = s + peak_time(y[int(s * RATE):int(e * RATE)])
                s = max(s, pk - cap * 0.35)
                e = s + cap
            trim = [round(s, 3), round(e, 3)]
            y = y[int(s * RATE):int(e * RATE)]
        elif dur > MAX_CUT[slot["role"]]:
            y = y[:int(MAX_CUT[slot["role"]] * RATE)]
            trim = [0.0, MAX_CUT[slot["role"]]]
        y = fade(trim_silence(y))
    info = {"source": "openverse", "openverse_id": it.get("id"), "title": it.get("title"), "creator": it.get("creator"),
            "creator_url": it.get("creator_url"), "provider": it.get("provider"), "source_site": it.get("source"),
            "url": it.get("url"), "landing_url": it.get("foreign_landing_url"), "licence": it.get("license"),
            "licence_version": it.get("license_version"), "licence_url": it.get("license_url"),
            "original_seconds": round(dur, 2), "trim_s": trim,
            "licence_short": f"{(it.get('license') or '').upper()} {it.get('license_version') or ''}".strip()}
    return y, info


# ------------------------------------------------------------------ listening
def listen(path: Path, verify: str) -> dict:
    m = api().match(str(path), verify)
    d = api().describe(str(path))
    ast = d.get("audioset") or []
    tags = [{"term": t.get("term"), "z": t.get("z")} for t in (d.get("top_tags") or [])[:3]]
    return {"z": m.get("z"), "verdict": m.get("verdict"), "match_summary": m.get("summary"),
            "describe": d.get("summary"), "top_tags": tags, "audioset": ast,
            "music_labels": [a for a in ast if a.get("p", 0) >= 0.10
                             and "bird" not in a["label"].lower()   # bird song is nature, not music
                             and any(w in a["label"].lower() for w in MUSIC_WORDS)]}


# ------------------------------------------------------------------ build
def build_slot(ch: str, chspec: dict, slot: dict, spec: dict, kit_dir: Path, tmp: Path) -> dict:
    lv, vf = spec["levels"], spec["verify"]
    strict = bool(chspec.get("strict_no_music"))
    attempts, best = [], None
    for ci, cand in enumerate(slot["cands"]):
        kind = "earshot" if "earshot" in cand else "openverse"
        sources: list = [cand]
        if kind == "openverse":
            try:
                sources = openverse_items(cand["openverse"], slot["role"], lv["bed_seconds"])
            except Exception as e:  # noqa: BLE001
                attempts.append({"cand": cand, "error": f"openverse search: {e}"})
                continue
            if not sources:
                attempts.append({"cand": cand, "error": "openverse: no CC0/PDM result fits"})
                continue
        for si, src in enumerate(sources):
            work = tmp / f"{ch}_{slot['name']}_{ci}_{si}"
            work.mkdir(parents=True, exist_ok=True)
            try:
                if kind == "earshot":
                    y, info = from_earshot(src, slot, work, lv["bed_seconds"])
                else:
                    y, info = from_openverse_item(src, slot, work, lv["bed_seconds"])
                if len(y) < int(0.05 * RATE) or np.abs(y).max() < 1e-4:
                    raise ValueError("silent or empty render")
                y, loud = normalise(y, slot["role"], lv)
                cand_path = work / "final.wav"
                write(cand_path, y)
                ears = listen(cand_path, slot["verify"])
            except Exception as e:  # noqa: BLE001
                attempts.append({"cand": cand, "item": src.get("title") if kind == "openverse" else None,
                                 "error": f"{type(e).__name__}: {e}"})
                continue
            rejected = None
            if strict and ears["music_labels"]:
                rejected = "heard as music/instrument/bell: " + ", ".join(
                    f"{a['label']} {a['p']:.2f}" for a in ears["music_labels"])
            att = {"cand": cand, "source": info["source"], "title": info.get("title") or info.get("design"),
                   "z": ears["z"], "verdict": ears["verdict"], "rejected": rejected}
            attempts.append(att)
            if rejected or ears["z"] is None:
                continue
            row = {"info": info, "loud": loud, "ears": ears, "path": cand_path, "y": y}
            if best is None or ears["z"] > best["ears"]["z"]:
                best = row
            if ears["z"] >= vf["keep_z"]:
                break
        if best and best["ears"]["z"] >= vf["keep_z"]:
            break
    entry = {"channel": ch, "name": slot["name"], "role": slot["role"], "verify": slot["verify"], "attempts": attempts}
    if best is None or best["ears"]["z"] < vf["weak_z"]:
        entry["status"] = "dropped"
        entry["why"] = ("no candidate rendered or passed the gates" if best is None else
                        f"best listening fit z {best['ears']['z']:+.2f} < {vf['weak_z']} ({best['info'].get('design') or best['info'].get('title')})")
        return entry
    dst = kit_dir / ch / f"{slot['name']}.wav"
    write(dst, best["y"])
    src = best["info"]
    if src["source"] == "openverse":
        USED_OPENVERSE.add(src.get("openverse_id"))
    else:
        USED_DESIGNS[src["design"]] = max(USED_DESIGNS.get(src["design"], 0), src.get("seed", 0)) + 1
    entry.update(status="ok" if best["ears"]["z"] >= vf["keep_z"] else "weak", file=str(dst.relative_to(kit_dir.parent)),
                 source=best["info"], loudness=best["loud"], ears=best["ears"])
    if slot["role"] == "bed":
        entry["loudness"]["loop_seam_db"] = seam_jump(best["y"])
    return entry


def place(buf: np.ndarray, y: np.ndarray, t: float, align_peak: bool = False) -> None:
    s = int(t * RATE - (peak_time(y) * RATE if align_peak else 0))
    s = max(0, s)
    e = min(len(buf), s + len(y))
    buf[s:e] += y[:e - s]


def demo(ch: str, entries: list[dict], root: Path, dst: Path, seconds: float = 20.0) -> dict | None:
    """Fixed timeline: bed under everything; transitions peak at 3, 8, 13 s; hits at 5.5 and 15.5 s; no voice."""
    ok = [e for e in entries if e.get("file")]
    beds = [e for e in ok if e["role"] == "bed"]
    trans = [e for e in ok if e["role"] == "transition"]
    hits = [e for e in ok if e["role"] == "hit"]
    if not beds and not trans and not hits:
        return None
    n = int(seconds * RATE)
    buf = np.zeros((n, 2))
    used = {}
    if beds:
        b = load(root / beds[0]["file"])
        reps = int(np.ceil(n / len(b))) + 1
        bed = np.tile(b, (reps, 1))[:n]
        buf += fade(bed, 0.8, 1.5)
        used["bed"] = beds[0]["name"]
    for t, e in zip((3.0, 8.0, 13.0), (trans * 3)[:3] if trans else []):
        place(buf, load(root / e["file"]), t, align_peak=True)
        used.setdefault("transitions", []).append({"t": t, "name": e["name"]})
    for t, e in zip((5.5, 15.5), (hits * 2)[:2] if hits else []):
        place(buf, load(root / e["file"]), t)
        used.setdefault("hits", []).append({"t": t, "name": e["name"]})
    raw = {"lufs_i": integrated_lufs(buf), "true_peak_db": true_peak_db(buf)}
    # the kit levels assume a voice at about -14 LUFS on top; with no voice the demo is lifted as a whole (one gain,
    # balance unchanged) so it is easy to hear; a fast limiter keeps the hit transients under -1.5 dBTP
    g = -18.0 - raw["lufs_i"]
    pre = dst.with_name(dst.name + "_pre.wav")
    write(pre, buf * 10 ** (g / 20))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(pre), "-af",
                    "alimiter=limit=0.84:attack=1:release=60:level=false", "-ar", str(RATE), "-c:a", "pcm_s24le",
                    str(dst.with_suffix(".wav"))], check=True)
    pre.unlink()
    out = load(dst.with_suffix(".wav"))
    tp = true_peak_db(out)
    if tp > -1.0:      # sharp clicks overshoot between samples: one more trim to -1 dBTP
        out *= 10 ** ((-1.0 - tp) / 20)
        write(dst.with_suffix(".wav"), out)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(dst.with_suffix(".wav")), "-b:a", "192k",
                    str(dst.with_suffix(".mp3"))], check=True)
    return {"channel": ch, "wav": str(dst.with_suffix(".wav").relative_to(root)),
            "mp3": str(dst.with_suffix(".mp3").relative_to(root)), "timeline": used,
            "kit_level_mix": raw, "demo_gain_db": round(g, 2),
            "final": {"lufs_i": integrated_lufs(out), "true_peak_db": true_peak_db(out)}}


def report_md(entries: list[dict], demos: list[dict]) -> str:
    L = ["# Sound kit ears report", "",
         "Listening by earshot (CLAP match z + AudioSet tagger). z >= 2.5 kept, 2.0-2.5 kept as weak, < 2.0 dropped.",
         "Loudness: lufs_i integrated, lufs_m_max momentary max, tp true peak (dBFS).", ""]
    for ch in dict.fromkeys(e["channel"] for e in entries):
        L += [f"## {ch}", "", "| slot | role | status | source | licence | z | verdict | lufs_i | lufs_m_max | tp | s |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
        for e in (x for x in entries if x["channel"] == ch):
            if e["status"] == "dropped":
                L.append(f"| {e['name']} | {e['role']} | DROPPED | - | - | - | - | - | - | - | - |")
                continue
            s, l, ea = e["source"], e["loudness"], e["ears"]
            src = (f"earshot `{s['design']}`" if s["source"] == "earshot"
                   else f"Openverse: [{s['title']}]({s['landing_url']}) by {s['creator']}")
            L.append(f"| {e['name']} | {e['role']} | {e['status']} | {src} | {s['licence_short']} | {ea['z']:+.2f} | "
                     f"{ea['verdict']} | {l['lufs_i']} | {l['lufs_m_max']} | {l['true_peak_db']} | {l['seconds']} |")
        L.append("")
        for e in (x for x in entries if x["channel"] == ch):
            if e["status"] == "dropped":
                L.append(f"- **{e['name']}** dropped: {e['why']}")
            else:
                L.append(f"- **{e['name']}** heard as: {e['ears']['describe']}")
        d = next((x for x in demos if x and x["channel"] == ch), None)
        if d:
            L += ["", f"Demo: `{d['mp3']}` (timeline {json.dumps(d['timeline'])})"]
        L.append("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", default=str(HERE / "kits.json"))
    ap.add_argument("--out", default="lab/out/sound")
    ap.add_argument("--channels", default="", help="comma list; empty = all")
    a = ap.parse_args()
    spec = json.loads(Path(a.spec).read_text())
    root = Path(a.out)
    kit_dir = root / "kits"
    if root.exists():
        shutil.rmtree(root)
    (root / "demos").mkdir(parents=True)
    tmp = Path(tempfile.mkdtemp(prefix="soundkit_"))
    only = {c for c in a.channels.split(",") if c}
    entries, demos = [], []
    t0 = time.time()
    for ch, chspec in spec["channels"].items():
        if only and ch not in only:
            continue
        ch_entries = []
        for slot in chspec["slots"]:
            ts = time.time()
            try:
                e = build_slot(ch, chspec, slot, spec, kit_dir, tmp)
            except Exception as ex:  # noqa: BLE001
                traceback.print_exc()
                e = {"channel": ch, "name": slot["name"], "role": slot["role"], "status": "dropped",
                     "why": f"crash: {type(ex).__name__}: {ex}", "attempts": []}
            e["build_s"] = round(time.time() - ts, 1)
            print(f"[{ch}] {slot['name']}: {e['status']}"
                  + (f" z {e['ears']['z']:+.2f} via {e['source']['source']}" if e.get("ears") else f" ({e.get('why')})"),
                  flush=True)
            ch_entries.append(e)
        entries += ch_entries
        try:
            demos.append(demo(ch, ch_entries, root, root / "demos" / f"{ch}_demo"))
        except Exception:  # noqa: BLE001
            traceback.print_exc()
    manifest = {"built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "earshot": {
        "repo": EARSHOT_REPO, "commit": os.environ.get("EARSHOT_COMMIT", "?"), "licence": EARSHOT_LICENCE},
        "openverse": {"api": OPENVERSE, "licences_accepted": sorted(OK_LICENCES)},
        "levels": spec["levels"], "sample_rate": RATE,
        "sounds": [{k: v for k, v in e.items() if k in ("channel", "name", "role", "status", "file", "source", "loudness", "why")}
                   | ({"z": e["ears"]["z"], "verdict": e["ears"]["verdict"]} if e.get("ears") else {})
                   for e in entries]}
    (root / "manifest.json").write_text(json.dumps(manifest, indent=1, default=str))
    for ch in dict.fromkeys(e["channel"] for e in entries):   # each kit folder carries its own manifest too
        if (kit_dir / ch).exists():
            (kit_dir / ch / "kit.json").write_text(json.dumps(
                [s for s in manifest["sounds"] if s["channel"] == ch], indent=1, default=str))
    (root / "report.json").write_text(json.dumps({"entries": entries, "demos": demos, "seconds": round(time.time() - t0)},
                                                 indent=1, default=str))
    (root / "report.md").write_text(report_md(entries, [d for d in demos if d]))
    bad = [e for e in entries if e["status"] == "dropped"]
    print(f"done in {time.time() - t0:.0f} s: {len(entries) - len(bad)} kept, {len(bad)} dropped")
    shutil.rmtree(tmp, ignore_errors=True)
    if not entries or len(bad) == len(entries):
        sys.exit(1)


if __name__ == "__main__":
    main()
