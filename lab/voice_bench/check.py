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


def songs(d: Path, asr) -> dict:
    words = bench.CFG["song"]["words"]
    rep = {}
    for wav in sorted(d.glob("*.wav")):
        a = load16(wav)
        segs, info = asr.transcribe(a, word_timestamps=True, beam_size=5, condition_on_previous_text=False)
        hw = [w for s in segs for w in (s.words or [])]
        found = []
        for ex in words:
            best = min(hw, key=lambda w: min(bench._cer(ex["native"], w.word), bench._cer(ex["roman"], w.word)), default=None)
            if best is None:
                found.append({"code": ex["code"], "pass": False, "why": "nothing heard"})
                continue
            s0, s1 = max(0, int((best.start - 0.3) * 16000)), int((best.end + 0.3) * 16000)
            sg, _ = asr.transcribe(a[s0:s1], language=ex["code"], beam_size=5, condition_on_previous_text=False)
            heard = " ".join(x.text.strip() for x in sg)
            c = min([bench._cer(ex["native"], heard), bench._cer(ex["roman"], heard)] +
                    [min(bench._cer(ex["native"], t), bench._cer(ex["roman"], t)) for t in heard.split()])
            found.append({"code": ex["code"], "at": round(best.start, 2), "first_pass": best.word.strip(), "heard": heard,
                          "cer": c, "pass": c <= 0.35})
        rep[wav.name] = {"lang": info.language, "text": " ".join(w.word.strip() for w in hw),
                         "first_word_s": round(hw[0].start, 2) if hw else None, "words": found,
                         "all_pass": all(f["pass"] for f in found)}
        print(wav.name, "PASS" if rep[wav.name]["all_pass"] else "fail", rep[wav.name]["text"][:160], "|",
              [(f["code"], f.get("heard"), f.get("cer")) for f in found], flush=True)
    return rep


if __name__ == "__main__":
    main()
