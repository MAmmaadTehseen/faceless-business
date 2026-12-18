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


def cer(want: str, heard: str) -> float:
    a, b = roman(want), roman(heard)
    if not a or not b:
        return 1.0
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    same = sum(m.size for m in sm.get_matching_blocks())
    return round(1 - 2 * same / (len(a) + len(b)), 3)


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
    for ex in words:
        miss = lambda t: min(cer(ex["native"], t), cer(ex["roman"], t))  # noqa: E731
        best = min(hw, key=lambda w: miss(w["w"]), default=None)
        if best is None:
            checks.append({"code": ex["code"], "native": ex["native"], "pass": False, "heard": "", "cer": 1.0})
            continue
        s0, s1 = max(0, int((best["s"] - 0.3) * 16000)), int((best["e"] + 0.3) * 16000)
        sg, _ = asr.transcribe(a[s0:s1], language=ex["code"], beam_size=5, condition_on_previous_text=False)
        heard = " ".join(x.text.strip() for x in sg)
        c = min(miss(t) for t in [heard, *heard.split()])
        # the language recogniser often returns nothing for a 1 s clip: a near-exact sound match in the full pass counts
        near = miss(best["w"])
        c = min(c, near) if near <= 0.15 else c
        checks.append({"code": ex["code"], "native": ex["native"], "at": best["s"], "first_pass": best["w"],
                       "heard": heard, "cer": c, "pass": c <= limit})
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
    for seed in job["seeds"]:
        if done and time.time() - began + longest > job.get("time_budget_s", 3000):
            print("time budget reached, no further seeds", flush=True)
            break
        t = time.time()
        wav = out / f"s{seed}.wav"
        if not wav.exists():
            params = GenerationParams(caption=job["caption"], lyrics=job["lyrics"], bpm=job["bpm"],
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
