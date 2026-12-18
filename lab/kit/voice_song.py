"""lab/kit/voice_song.py: ACE-Step 1.5 song worker for Ten Tongues song mode (2026-12-18). Runs INSIDE the song venv
(lab/chant/song.py ensure_env builds it), never in the lab env: its torch pin differs from Kokoro's.

  python voice_song.py job.json

job.json = {"repo": ACE-Step checkout, "caption", "lyrics", "bpm", "duration", "vocal_language", "seeds": [..],
            "out": dir, "words": [{"code", "native", "roman"}], "whisper": "small"}
For each seed: out/s<seed>.wav (48 kHz stereo song) and out/s<seed>.json =
  {"words": [{"w", "s", "e", "p"}] (whisper, any language),
   "checks": [{"code", "native", "at", "heard", "cer", "pass"}]   (clip round the best match, transcribed with
             language=<code>; character error rate after romanising both sides)}
The caller (lab/chant/song.py) decides which seed passes; this file only makes and measures. Writes out/done.json last.
Licences: ACE-Step 1.5 MIT, faster-whisper MIT, anyascii ISC (lab/kit/VOICE_LICENCES.md).
"""
from __future__ import annotations

import difflib
import json
import re
import sys
import time
from pathlib import Path


def roman(s: str) -> str:
    from anyascii import anyascii
    return re.sub(r"[^a-z]", "", anyascii(s).lower())


def sound(r: str) -> str:
    """Guide spellings (Mahlahkoh) and the recogniser's (malako) meet: only the silent-h vowels of OUR guide."""
    return re.sub(r"(ah|oh|eh)(?![aeiou])", lambda m: m.group(1)[0], r).replace("ee", "i").replace("oo", "u")


def cer(want: str, heard: str) -> float:
    a, b = roman(want), roman(heard)
    return min(_cer(a, b), _cer(sound(a), b))


def _cer(a: str, b: str) -> float:
    if not a or not b:
        return 1.0
    best = 1.0
    for k in (1, 2, 3):   # the song repeats each word; languages without spaces are heard as one run (kakao -> kakaokakao)
        sm = difflib.SequenceMatcher(None, a * k, b, autojunk=False)
        same = sum(m.size for m in sm.get_matching_blocks())
        best = min(best, 1 - 2 * same / (len(a) * k + len(b)))
    return round(best, 3)


FRAME = {"they", "say", "said", "it", "in", "can", "you", "guess", "the", "word", "its"}


def spans(hw: list[dict], words: list[dict], total: float) -> list[tuple[float, float]]:
    """Where each word may be: between the previous line's country and its own country (the sung line is "X, X, they say
    it in <land>"), the English word after the last country. Without this "Papa" was matched to "Japan"."""
    ends, k0 = [], 0
    for ex in words:
        hit = None
        if ex.get("land"):
            last = ex["land"].split()[-1]
            hit = next((k for k in range(k0, len(hw)) if cer(last, hw[k]["w"]) <= 0.3), None)
        if hit is not None:
            k0 = hit + 1
        ends.append(hit)
    out = []
    for i, ex in enumerate(words):
        prev = next((ends[j] for j in range(i - 1, -1, -1) if ends[j] is not None), None)
        nxt = next((ends[j] for j in range(i, len(words)) if ends[j] is not None), None)
        out.append((hw[prev]["e"] if prev is not None else 0.0, hw[nxt]["s"] if nxt is not None else total))
    return out


def to16k(path: Path):
    import numpy as np
    import soundfile as sf
    a, sr = sf.read(path, dtype="float32")
    a = a.mean(axis=1) if a.ndim > 1 else a
    if sr != 16000:
        from scipy.signal import resample_poly
        a = resample_poly(a, 16000, sr).astype(np.float32)
    return a


def vocals_only(path: Path, model):
    """Singer without the band (Demucs, MIT): only for judging the words, never in the output."""
    import soundfile as sf
    import torch
    from demucs.apply import apply_model
    from scipy.signal import resample_poly
    a, sr = sf.read(path, dtype="float32", always_2d=True)
    a = a[:, :2] if a.shape[1] > 1 else a.repeat(2, axis=1)
    x = torch.from_numpy(resample_poly(a, model.samplerate, sr, axis=0).astype("float32").T.copy())
    m, s = x.mean(), x.std() + 1e-8
    with torch.no_grad():
        y = apply_model(model, ((x - m) / s)[None], device="cpu")[0] * s + m
    return resample_poly(y[model.sources.index("vocals")].mean(0).numpy(), 16000, model.samplerate).astype("float32")


def hear(asr, a, words: list[dict], limit: float) -> tuple[list[dict], list[dict], str]:
    segs, info = asr.transcribe(a, word_timestamps=True, beam_size=5, condition_on_previous_text=False)
    hw = [{"w": w.word.strip(), "r": roman(w.word), "s": round(w.start, 3), "e": round(w.end, 3),
           "p": round(w.probability, 2)} for s in segs for w in (s.words or [])]
    checks = []
    for ex, (lo, hi) in zip(words, spans(hw, words, len(a) / 16000)):
        miss = lambda t: min(cer(f, t) for f in (ex["native"], ex["roman"], *(ex.get("also") or [])))  # noqa: E731
        inside = [w for w in hw if w["s"] >= lo - 0.05 and w["e"] <= hi + 0.05]
        best = min((w for w in inside if w["r"] not in FRAME), key=lambda w: miss(w["w"]), default=None)
        clips = []
        if best is not None:
            clips.append((best["s"] - 0.3, best["e"] + 0.3))
        if ex.get("land"):   # the whole "X, X" part of the line, up to "they say it in"
            stop = next((w["s"] for w in inside if w["r"] in ("they", "say") and w["s"] > lo + 0.5), min(hi, lo + 4.0))
            clips.append((lo, stop + 0.1))
        if not clips:
            checks.append({"code": ex["code"], "native": ex["native"], "pass": False, "heard": "", "cer": 1.0})
            continue
        tries = []
        for c0, c1 in clips:
            x0, x1 = max(0, int(max(c0, lo - 0.1) * 16000)), int(min(c1, hi + 0.1) * 16000)
            if x1 - x0 < 1600:
                continue
            sg, _ = asr.transcribe(a[x0:x1], language=ex["code"], beam_size=5, condition_on_previous_text=False)
            heard = " ".join(x.text.strip() for x in sg)
            tries.append((min(miss(t) for t in [heard, *heard.split()]), heard))
        c, heard = min(tries, default=(1.0, ""))
        # the language recogniser often returns nothing for a 1 s clip: a near-exact sound match in the full pass counts
        near = miss(best["w"]) if best else 1.0
        c = min(c, near) if near <= 0.15 else c
        checks.append({"code": ex["code"], "native": ex["native"], "at": best["s"] if best else round(lo, 3),
                       "first_pass": best["w"] if best else "", "span": [round(lo, 2), round(hi, 2)],
                       "heard": heard, "cer": c, "pass": c <= (min(limit, 0.08) if ex["code"] == "en" else limit)})   # crabby, crabe: not crab
    return hw, checks, info.language


def measure(asr, sep, wav: Path, words: list[dict], limit: float) -> dict:
    """Each word is judged in the full mix and with the singer alone; the better hearing counts."""
    hw, checks, lang = hear(asr, to16k(wav), words, limit)
    out = {"lang": lang, "words": hw, "checks": checks}
    if sep is not None:
        hv, cv, _ = hear(asr, vocals_only(wav, sep), words, limit)
        out["words_vocals"] = hv
        out["checks"] = [a if a["cer"] <= b["cer"] else {**b, "from": "vocals"} for a, b in zip(checks, cv)]
    return out


def main() -> None:
    job = json.loads(Path(sys.argv[1]).read_text())
    out = Path(job["out"])
    out.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, job["repo"])
    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationConfig, GenerationParams, generate_music
    from acestep.llm_inference import LLMHandler
    from faster_whisper import WhisperModel
    t = time.time()
    dit = AceStepHandler()
    st = dit.initialize_service(project_root=job["repo"], config_path=job.get("model", "acestep-v15-sft"), device="cpu")
    print("dit", round(time.time() - t, 1), str(st)[:120], flush=True)
    asr = WhisperModel(job.get("whisper", "small"), device="cpu", compute_type="int8")
    try:
        from demucs.pretrained import get_model
        sep = get_model("htdemucs").eval()
    except Exception as e:  # noqa: BLE001
        print("no vocal separator, mix only:", repr(e)[:300], flush=True)
        sep = None
    none = LLMHandler()
    done, began, longest = [], time.time(), 0.0
    for n, seed in enumerate(job["seeds"]):
        if done and time.time() - began + longest > job.get("time_budget_s", 3000):
            print("time budget reached, no further seeds", flush=True)
            break
        t = time.time()
        wav = out / f"s{seed}.wav"
        if not wav.exists():
            params = GenerationParams(caption=job["caption"], lyrics=(job.get("lyrics_alt") if n % 2 else None) or job["lyrics"], bpm=job["bpm"],
                                      duration=job["duration"], vocal_language=job["vocal_language"],
                                      inference_steps=job.get("steps", 50), shift=job.get("shift", 1.0),
                                      guidance_scale=job.get("guidance", 7.0), seed=seed, thinking=False,
                                      use_cot_language=False, use_cot_caption=False)
            cfg = GenerationConfig(batch_size=1, use_random_seed=False, seeds=[seed], audio_format="wav")
            res = generate_music(dit, none, params, cfg, save_dir=str(out / f"_s{seed}"))
            if not res.success:
                print("seed", seed, "failed", str(res.error)[:300], flush=True)
                continue
            Path(res.audios[0]["path"]).replace(wav)
        m = measure(asr, sep, wav, job["words"], job.get("cer_max", 0.35))
        m["compute_s"] = round(time.time() - t, 1)
        m["forms_r"] = [[roman(f) for f in fs] for fs in job.get("forms", [])]   # token spellings, romanised here
        (out / f"s{seed}.json").write_text(json.dumps(m, ensure_ascii=False, indent=1))
        done.append(seed)
        longest = max(longest, time.time() - t)
        print("seed", seed, m["compute_s"], "s", [(c["code"], c["heard"], c["cer"]) for c in m["checks"]], flush=True)
        if job.get("stop_on_pass") and all(c["pass"] for c in m["checks"]):
            break
    (out / "done.json").write_text(json.dumps({"seeds": done}))


if __name__ == "__main__":
    main()
