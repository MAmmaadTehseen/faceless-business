"""lab/chant/song.py: Ten Tongues song mode (2026-12-18, owner: "make real songs, not pitch-shifted words").

One AI singer sings the whole Short (ACE-Step 1.5, MIT) instead of separate TTS words stretched onto a made beat.
Off by default: lab/chant/song.json "enabled" (or data "audio": "song", or env CHANT_AUDIO=song) turns it on.

How it fits the existing builder (lab/chant/build.py) without touching cards, judge or checks:
  * lyrics are written in code from the same event plan the chant uses (build.plan, guess3 only): "native, echo, they
    say it in <country>" per language, then "Can you guess the word? It's <word>!". Full lines are needed: the singer
    mumbles bare shouted words (rounds 2-4, lab/voice_bench). The fast round is shown, not sung;
  * ACE-Step sings it (own venv, lab/kit/voice_song.py), a few free seeds;
  * Whisper finds when each token is sung; every language's word is re-heard by a recogniser told THAT language and
    must match its spelling (character error rate <= cer_max after romanising) -> pronunciation gate;
  * the song is cut so the first sung word lands at build.OFFSET (0.1 s), and the beat grid (beat_t) is replaced by
    the sung times, so cards, mouths and gestures follow the singer (build.make_props unchanged).
Any failure (install, no passing seed, timing out of range) returns None and the caller builds today's chant, so a
Short always ships with checked pronunciation.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
CFG_PATH = HERE / "song.json"
RUDE = {"crap", "fuck", "fucking", "fucked", "shit", "bitch", "cunt", "cock", "dick", "pussy", "slut", "whore"}
WORKER = HERE.parent / "kit" / "voice_song.py"
_SUNG = []   # songs computed in this process: one per job (~30 min each), later tries build the chant so a post never hits the job limit


def cfg() -> dict:
    return json.loads(CFG_PATH.read_text())


def wanted(data: dict) -> bool:
    mode = os.environ.get("CHANT_AUDIO") or data.get("audio")
    if mode:
        return str(mode).lower() == "song"
    return bool(cfg().get("enabled"))


# ------------------------------------------------------------------ environment (own venv, built once per runner)
def ensure_env(c: dict) -> tuple[str, str]:
    env = Path(os.environ.get("SONG_ENV", "/tmp/songenv"))
    repo = Path(os.environ.get("SONG_REPO", "/tmp/ace-step"))
    py = env / "bin" / "python"
    ok = env / ".ready"
    if ok.exists():
        return str(py), str(repo)
    sh = lambda *a: subprocess.run(list(a), check=True)  # noqa: E731
    if not (repo / "pyproject.toml").exists():
        sh("git", "clone", "-q", c["repo_url"], str(repo))
        sh("git", "-C", str(repo), "checkout", "-q", c["repo_commit"])
    sh(sys.executable, "-m", "venv", str(env))
    pip = [str(py), "-m", "pip", "install", "-q"]
    torch = ["torch==2.10.0", "torchaudio==2.10.0", "torchvision==0.25.0", "--index-url", "https://download.pytorch.org/whl/cpu"]
    sh(*pip, *torch)
    import tomllib
    deps = tomllib.loads((repo / "pyproject.toml").read_text())["project"]["dependencies"]
    skip = ("torch", "torchvision", "torchaudio", "mlx", "nano-vllm")
    req = []
    for d in deps:
        name, _, marker = d.partition(";")
        if "win32" in marker or "darwin" in marker or "== 'aarch64'" in marker:
            continue
        if re.split(r"[=<>\[~! ]", name.strip())[0] in skip:
            continue
        req.append(name.strip())
    sh(*pip, *req, "faster-whisper", "anyascii", "soundfile", "scipy", "demucs")
    sh(*pip, "--no-deps", "-e", str(repo))
    sh(*pip, "--force-reinstall", "--no-deps", *torch)
    ok.write_text("ok")
    return str(py), str(repo)


# ------------------------------------------------------------------ lyrics from the event plan
def sung(lg: dict, c: dict, script_of) -> str:
    """What the singer gets: the native spelling when it is Latin script (respelling it made it worse: cangrejo vs
    cangreho), else the respelling from the pronunciation guide (mee-zoo -> Meezoo)."""
    if script_of(lg["native"]) == "latin":
        return lg["native"]
    if lg["code"] == "zh" and pinyin(lg["native"]):
        return pinyin(lg["native"]).capitalize()
    return lg["guide"].replace("-", "").replace(" ", "").capitalize()


def pinyin(native: str) -> str:
    """宝宝 -> 'baobao': the model's own guide said 'ba-BAO', both singers sang it and the Chinese check failed (2026-12-18)."""
    try:
        from pypinyin import lazy_pinyin   # comes with Kokoro's Mandarin voice
    except ImportError:
        return ""
    got = "".join(lazy_pinyin(native))
    return got if got.isascii() and got.isalpha() else ""


def respelled(lg: dict, c: dict, script_of) -> str:
    """Every other seed sings the guide spelling: some native spellings are read as English (pane -> pain)."""
    return lg["guide"].replace("-", "").replace(" ", "").capitalize()


def lyrics(data: dict, events: list[dict], c: dict, script_of, sung=sung) -> tuple[str, list[dict]]:
    langs = data["languages"]
    up = lambda s: s[0].upper() + s[1:]  # noqa: E731
    toks = []
    for e in events:
        if e["kind"] in ("native", "echo", "fast"):
            lg = langs[e["li"]]
            toks.append({**e, "sing": sung(lg, c, script_of), "forms": [lg["native"], lg["tts_text"], lg["guide"]],
                         "silent": e["kind"] == "fast"})
        elif e["kind"] == "name":
            land = c["countries"][langs[e["li"]]["code"]]
            toks.append({**e, "sing": land, "forms": [land]})
        else:
            toks.append({**e, "sing": e["text"], "forms": [e["text"]]})
    text = ["[Verse]"]
    for lg in langs:
        w = up(sung(lg, c, script_of))
        text.append(f"{w}, {w}, they say it in {c['countries'][lg['code']]}")
    text += ["", "[Chorus]", f"Can you guess the word? It's {data['word'].lower()}!"]
    return "\n".join(text) + "\n", toks


# ------------------------------------------------------------------ sung-time alignment
def _sound(s: str) -> str:
    """Rough sound key of a romanised word: respellings (mee-zoo, AH-gwah) and Whisper's spellings (mizu, agua) meet."""
    s = re.sub(r"[^a-z]", "", s.lower())
    for a, b in (("ee", "i"), ("oo", "u"), ("ah", "a"), ("eh", "e"), ("oh", "o"), ("ou", "u"), ("ph", "f"),
                 ("kh", "k"), ("y", "i"), ("w", "u"), ("c", "k"), ("q", "k")):
        s = s.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", s)


def _close(a: str, b: str) -> float:
    import difflib
    a, b = _sound(a), _sound(b)
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def align(toks: list[dict], heard: list[dict], forms_r: list[list[str]] | None = None, look: int = 7) -> list[float | None]:
    """Greedy in-order match: each token takes the best heard word among the next `look` words (ratio >= 0.5).
    Spellings are compared romanised (the worker romanises non-Latin forms and heard words with anyascii)."""
    times, j = [], 0
    for i, t in enumerate(toks):
        if t.get("silent"):   # shown on screen only (fast round): placed between its sung neighbours
            times.append(None)
            continue
        # "Can you guess the word? It's" stands before the English word
        reach = look + 4 if t["kind"] == "en" else look
        forms = (forms_r[i] if forms_r and i < len(forms_r) else []) + t["forms"] + [t["sing"]]
        best, bi = 0.0, None
        for k in range(j, min(len(heard), j + reach)):
            h = heard[k].get("r") or heard[k]["w"]
            r = max(_close(f, h) for f in forms)
            if r > best:
                best, bi = r, k
        if bi is not None and best >= 0.5:
            times.append(heard[bi]["s"])
            j = bi + 1
        else:
            times.append(None)
    return times


def _fill(times: list[float | None]) -> list[float] | None:
    known = [(i, t) for i, t in enumerate(times) if t is not None]
    if len(known) < 2:
        return None
    out = []
    for i, t in enumerate(times):
        if t is not None:
            out.append(t)
            continue
        lo = max((k for k in known if k[0] < i), default=None, key=lambda k: k[0])
        hi = min((k for k in known if k[0] > i), default=None, key=lambda k: k[0])
        if lo and hi:
            out.append(lo[1] + (hi[1] - lo[1]) * (i - lo[0]) / (hi[0] - lo[0]))
        else:
            return None   # first or last token unheard: cannot place the loop ends
    return out


def judge(m: dict, toks: list[dict], c: dict, offset: float, lo_s: float, hi_s: float, song_len: float) -> dict:
    """Pass/fail of one seed plus the event times (seconds in the CUT song)."""
    checks = m["checks"]
    why = [f"{x['code']}: heard '{x.get('heard', '')}' (CER {x['cer']})" for x in checks if not x["pass"]]
    rude = {re.sub(r"[^a-z]", "", w["w"].lower()) for w in m["words"] + (m.get("words_vocals") or [])} & RUDE
    if rude:   # a sung word that comes across as a swear word never ships, whatever the gate says
        why.append(f"sounds like a swear word: {sorted(rude)}")
    # two listening passes (full mix, singer alone): times come from the one that hears more of the song in order
    raw = max((align(toks, w, m.get("forms_r")) for w in (m["words"], m.get("words_vocals") or []) if w),
              key=lambda r: sum(x is not None for x in r), default=[None] * len(toks))
    matched, want = sum(t is not None for t in raw), sum(not t.get("silent") for t in toks)
    if matched < c["min_matched"] * want:
        why.append(f"only {matched}/{want} sung words found in order")
    times = _fill(raw)
    if times is None:
        why.append("first or last sung word not found")
        return {"pass": False, "why": why, "matched": matched}
    if any(b - a < 0.12 for a, b in zip(times, times[1:])):
        why.append("two sung words closer than 0.12 s (misheard order)")
    shift = times[0] - offset
    cut = [round(t - shift, 3) for t in times]
    end = min(song_len - shift, cut[-1] + c["tail_s"])
    if not lo_s <= end <= hi_s:
        why.append(f"song part is {end:.1f} s, needs {lo_s}-{hi_s} s")
    return {"pass": not why, "why": why, "matched": matched, "shift": round(shift, 3), "times": cut,
            "seconds": round(end, 3)}


# ------------------------------------------------------------------ build
def build(data: dict, out: Path, B) -> dict | None:
    """Song version of build.build_audio. Returns the same stats dict, or None (caller falls back to the chant)."""
    c = cfg()
    if B.structure(data)["variant"] != "guess3":
        print("song mode: guess3 only, chant built", flush=True)
        return None
    events = B.plan(data)
    text, toks = lyrics(data, events, c, B.script_of)
    alt, _ = lyrics(data, events, c, B.script_of, sung=respelled)
    words = []
    for i, lg in enumerate(data["languages"]):
        words.append({"code": lg["code"], "native": lg["native"], "roman": sung(lg, c, B.script_of),
                      # kana for kanji (it romanises to its Chinese reading) and the guide shown on screen (SES-tah = cesta)
                      "also": [lg["tts_text"], lg["guide"]],
                      "land": c["countries"][lg["code"]]})
    words.append({"code": "en", "native": data["word"], "roman": data["word"]})
    job = {"caption": c["caption"], "lyrics": text, "lyrics_alt": alt, "bpm": c["bpm"], "duration": c["duration_s"],
           "vocal_language": c["vocal_language"], "seeds": c["seeds"], "words": words, "cer_max": c["cer_max"],
           "whisper": c["whisper"], "stop_on_pass": True, "model": c["model"],
           "steps": c["steps"], "guidance": c["guidance"], "shift": c["shift"], "time_budget_s": c["time_budget_s"], "forms": [t["forms"] + [t["sing"]] for t in toks]}
    key = hashlib.sha1(json.dumps([job, c["repo_commit"]], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]
    work = out / "song_cache" / key
    work.mkdir(parents=True, exist_ok=True)
    (work / "lyrics.txt").write_text(text)
    report = {"lyrics": text, "seeds": []}
    if _SUNG and not (work / "done.json").exists():
        print("song mode: this job already made its song, chant built", flush=True)
        return None
    try:
        py, repo = ensure_env(c)
        if not (work / "done.json").exists():
            _SUNG.append(key)
            (work / "job.json").write_text(json.dumps({**job, "repo": repo, "out": str(work)}, ensure_ascii=False))
            subprocess.run([py, str(WORKER), str(work / "job.json")], check=True, timeout=c["timeout_s"],
                           env={k: v for k, v in os.environ.items()   # the job is offline once Kokoro is cached
                                if k not in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "PYTHONPATH")} |
                           {"ACESTEP_GENERATION_TIMEOUT": "1500"})
    except Exception as e:  # noqa: BLE001
        report["error"] = repr(e)[:800]
        (out / "song_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))
        print("song mode failed, chant fallback:", report["error"], flush=True)
        return None
    lo_s, hi_s = c["seconds"]
    pick = None
    for seed in c["seeds"]:
        mp = work / f"s{seed}.json"
        if not mp.exists():
            continue
        m = json.loads(mp.read_text())
        a, sr = sf.read(work / f"s{seed}.wav", dtype="float32")
        j = judge(m, toks, c, B.OFFSET, lo_s, hi_s, len(a) / sr)
        report["seeds"].append({"seed": seed, **{k: v for k, v in j.items() if k != "times"}, "checks": m["checks"]})
        if j["pass"]:
            pick = (seed, j, a, sr)
            break
    (out / "song_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))
    if pick is None:
        print("song mode: no seed passed the pronunciation gate, chant fallback", flush=True)
        return None
    seed, j, a, sr = pick
    return place(data, out, B, toks, j, a, sr, seed, key)


def place(data, out, B, toks, j, a, sr, seed, key) -> dict:
    a = a if a.ndim > 1 else np.stack([a, a], 1)
    s0, s1 = int(j["shift"] * sr), int((j["shift"] + j["seconds"]) * sr)
    seg = a[max(0, s0):s1].copy()
    if s0 < 0:   # sung word earlier than OFFSET: pad
        seg = np.concatenate([np.zeros((-s0, 2), np.float32), seg])
    fade = int(0.012 * sr)
    seg[:fade] *= np.linspace(0, 1, fade)[:, None]
    seg[-int(0.25 * sr):] *= np.linspace(1, 0, int(0.25 * sr))[:, None]
    per = sr // B.FPS   # whole video frames: pad the last one with silence
    seg = np.concatenate([seg, np.zeros((-len(seg) % per, seg.shape[1]), np.float32)])
    T = len(seg) / sr
    times = j["times"]
    S = B.structure(data)
    # beat grid from the sung times: beats with an event take its time, beats without one sit between neighbours
    by_beat = {}
    for t, tk in zip(times, toks):
        by_beat.setdefault(tk["beat"], t)
    beat_t = []
    for k in range(S["beats"]):
        if k in by_beat:
            beat_t.append(by_beat[k])
        else:
            prev = max((b for b in by_beat if b < k), default=None)
            nxt = min((b for b in by_beat if b > k), default=None)
            if prev is not None and nxt is not None:
                beat_t.append(by_beat[prev] + (by_beat[nxt] - by_beat[prev]) * (k - prev) / (nxt - prev))
            elif prev is not None:
                beat_t.append(min(T - 0.05, by_beat[prev] + (k - prev) * 60 / float(data["bpm"])))
            else:
                beat_t.append(B.OFFSET)
    # mouths: vocal-band energy of the song, gated to the singer of each event
    frames = int(round(T * B.FPS))
    mono = seg.mean(1)
    per = sr // B.FPS
    spec = np.abs(np.fft.rfft(mono[: frames * per].reshape(frames, per) * np.hanning(per), axis=1))
    fq = np.fft.rfftfreq(per, 1 / sr)
    band = spec[:, (fq > 300) & (fq < 3400)].sum(1)
    band = np.clip(band / (np.percentile(band, 90) + 1e-9), 0, 1)
    placed, speak, gest, mouth = [], {}, {}, {}
    for i, (t, tk) in enumerate(zip(times, toks)):
        nxt = times[i + 1] if i + 1 < len(times) else T - 0.1
        dur = max(0.15, min(nxt - t - 0.02, 0.9))
        placed.append({**{k: v for k, v in tk.items() if k not in ("spec", "forms")}, "voice": f"acestep:s{seed}",
                       "beat_s": round(t, 4), "dur": round(dur, 3), "stretch": 1.0, "tail_cut_rel": 0.0,
                       "onset_s": round(t, 4), "err_ms": 0.0})
    for who in ("A", "B"):
        s, g = np.zeros(frames), np.zeros(frames)
        for p in placed:
            if p["who"] != who:
                continue
            f0, f1 = int(p["beat_s"] * B.FPS), int((p["beat_s"] + p["dur"]) * B.FPS)
            for f in range(max(0, f0 - 2), min(frames, f1 + 6)):
                s[f] = 1.0 if f0 <= f <= f1 else 0.5
            val = 1.0 if p["kind"] in ("native", "fast", "echo") else 2.0
            for f in range(max(0, f0 - 3), min(frames, f1 + 8)):
                g[f] = val
        speak[who] = [round(float(x), 2) for x in s]
        gest[who] = [round(float(x), 1) for x in g]
        mouth[who] = [round(float(x), 2) for x in band * (s >= 1.0)]
    # loudness: the song is already a full mix; normalise it the same way (-14 LUFS, -1.5 dBTP)
    raw = out / "song_cut.wav"
    sf.write(raw, seg, sr)
    import audio   # lab/kit (already on sys.path through build.py)
    mono24 = np.interp(np.arange(int(T * 24000)) / 24000, np.arange(len(mono)) / sr, mono).astype(np.float32)
    sf.write(out / "voice_stem.wav", mono24, 24000)
    ln = audio.mix(mono24, np.zeros(int(T * audio.RATE)), T, out / "mix.wav", duck_db=0.0)
    stats = {"bpm": float(data["bpm"]), "seconds": round(T, 3), "frames": frames, "lufs": ln["I"], "true_peak": ln["TP"],
             "first_word_s": placed[0]["onset_s"], "max_align_err_ms": 0.0, "max_stretch": 1.0, "words": placed,
             "audio": "song", "seconds_range": cfg()["seconds"], "song": {"engine": "ACE-Step 1.5 sft (MIT)", "seed": seed, "cache": key,
                                        "matched": j["matched"], "shift_s": j["shift"]}}
    (out / "audio_stats.json").write_text(json.dumps(stats, indent=1, ensure_ascii=False))
    props = B.make_props(data, frames, float(data["bpm"]), beat_t, placed, mouth, speak, gest)
    (out / "props.json").write_text(json.dumps(props, ensure_ascii=False))
    print(json.dumps({k: v for k, v in stats.items() if k != "words"}, indent=1, ensure_ascii=False))
    return stats
