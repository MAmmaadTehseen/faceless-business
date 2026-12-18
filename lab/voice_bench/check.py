"""lab/voice_bench/check.py: Whisper check of a finished voice-bench / voice-design run's artifacts (2026-12-18).
Audio is decoded with soundfile and passed as an array (faster-whisper's own decoder breaks on new PyAV versions).

  python check.py --out DIR      every wav: English transcript + first word time; acestep songs: per-language word check
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import bench


def load16(path: Path):
    import numpy as np
    import soundfile as sf
    a, sr = sf.read(path, dtype="float32")
    a = a.mean(axis=1) if a.ndim > 1 else a
    if sr != 16000:
        from scipy.signal import resample_poly
        a = resample_poly(a, 16000, sr).astype(np.float32)
    return a


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    out = ap.parse_args().out
    from faster_whisper import WhisperModel
    asr = WhisperModel("small", device="cpu", compute_type="int8")
    report = {}
    for wav in sorted(out.rglob("*.wav")):
        if "acestep" in wav.parts:
            continue
        a = load16(wav)
        segs, info = asr.transcribe(a, language="en", word_timestamps=True, beam_size=5)
        words = [{"w": w.word.strip(), "s": round(w.start, 2), "e": round(w.end, 2), "p": round(w.probability, 2)}
                 for s in segs for w in (s.words or [])]
        k = str(wav.relative_to(out))
        report[k] = {"seconds": round(len(a) / 16000, 2), "text": " ".join(w["w"] for w in words),
                     "first_word_s": words[0]["s"] if words else None, "words": words}
        print(k, "|", report[k]["text"][:300], flush=True)
    (out / "transcripts.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))
    if any(out.rglob("acestep")):
        for d in out.rglob("acestep"):
            if d.is_dir():
                (d.parent / "songcheck.json").write_text(json.dumps(songs(d, asr), indent=1, ensure_ascii=False))


def vocals_only(path: Path, model):
    """Singer without the band (Demucs htdemucs, MIT; used only to judge the words, never in the output)."""
    import soundfile as sf
    import torch
    from demucs.apply import apply_model
    from scipy.signal import resample_poly
    a, sr = sf.read(path, dtype="float32", always_2d=True)
    a = a[:, :2] if a.shape[1] > 1 else a.repeat(2, axis=1)
    a = resample_poly(a, model.samplerate, sr, axis=0).astype("float32")
    x = torch.from_numpy(a.T.copy())
    m, s = x.mean(), x.std() + 1e-8
    with torch.no_grad():
        y = apply_model(model, ((x - m) / s)[None], device="cpu")[0] * s + m
    v = y[model.sources.index("vocals")].mean(0).numpy()
    return resample_poly(v, 16000, model.samplerate).astype("float32")


def hear(a, asr, words: list[dict]) -> dict:
    segs, info = asr.transcribe(a, word_timestamps=True, beam_size=5, condition_on_previous_text=False)
    hw = [w for s in segs for w in (s.words or [])]
    found = []
    for ex in words:
        best = min(hw, key=lambda w: min(bench._cer(ex["native"], w.word), bench._cer(ex["roman"], w.word)), default=None)
        if best is None:
            found.append({"code": ex["code"], "pass": False, "heard": "", "cer": 1.0})
            continue
        s0, s1 = max(0, int((best.start - 0.3) * 16000)), int((best.end + 0.3) * 16000)
        sg, _ = asr.transcribe(a[s0:s1], language=ex["code"], beam_size=5, condition_on_previous_text=False)
        heard = " ".join(x.text.strip() for x in sg)
        c = min(min(bench._cer(ex["native"], x), bench._cer(ex["roman"], x)) for x in [heard, *heard.split()])
        # the language recogniser often returns nothing for a 1 s clip: a near-exact sound match in the full pass counts too
        near = min(bench._cer(ex["native"], best.word), bench._cer(ex["roman"], best.word))
        if near <= 0.15:
            c = min(c, near)
        found.append({"code": ex["code"], "at": round(best.start, 2), "first_pass": best.word.strip(), "heard": heard,
                      "cer": c, "pass": c <= 0.35})
    return {"lang": info.language, "text": " ".join(w.word.strip() for w in hw),
            "first_word_s": round(hw[0].start, 2) if hw else None, "words": found,
            "all_pass": all(f["pass"] for f in found)}


def songs(d: Path, asr) -> dict:
    rep = {}
    try:
        from demucs.pretrained import get_model
        sep = get_model("htdemucs").eval()
    except Exception as e:  # noqa: BLE001
        print("no separator:", repr(e)[:300])
        sep = None
    for wav in sorted(d.glob("*.wav")):
        vname = wav.stem.split("_", 1)[1].rsplit("_s", 1)[0]
        words = bench.CFG["song"]["variants"][vname]["words"]
        rep[wav.name] = {"mix": hear(load16(wav), asr, words)}
        if sep is not None:
            rep[wav.name]["vocals"] = hear(vocals_only(wav, sep), asr, words)
        for k, r in rep[wav.name].items():
            print(wav.name, k, "PASS" if r["all_pass"] else "fail", "|", r["text"],
                  [(f["code"], f["heard"], f["cer"]) for f in r["words"]], flush=True)
    return rep


if __name__ == "__main__":
    main()
