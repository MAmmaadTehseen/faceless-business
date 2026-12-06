"""lab/toon/wordless.py: audit that the characters' grunts are not words in any language.

Renders every character x expression grunt, runs local faster-whisper (multilingual if cached, so a 'word' in any
language counts), and flags any grunt Whisper transcribes CONFIDENTLY as speech (no_speech_prob < 0.5 and
avg_logprob > -0.8). Whisper hallucinates on non-speech, so low-confidence transcripts are expected and fine.

  .venv/bin/python lab/toon/wordless.py [out.json]   -> exit 1 when a grunt sounds like a word
"""
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine  # noqa: E402
import sound  # noqa: E402


def main(out: Path | None) -> int:
    from faster_whisper import WhisperModel
    model = None
    for name in ("small", "base", "small.en", "base.en", "tiny.en"):
        try:
            model = WhisperModel(name, device="cpu", compute_type="int8", local_files_only=True)
            break
        except Exception:  # noqa: BLE001
            continue
    if model is None:
        print("no cached whisper model; skipped")
        return 0
    rng = np.random.default_rng(7)
    rows, bad = [], 0
    if True:
        for key in ("crabwatch", "nightkettle"):
            S = engine.load_series(key)
            for ch, c in S["cast"].items():
                for e in engine.EXPRS:
                    y = sound.grunt(e, c["voice"], c["rig"], rng)
                    y = np.concatenate([np.zeros(8000), sound.norm(y) * 0.5, np.zeros(8000)])
                    y16 = np.convolve(y, np.ones(3) / 3, "same")[::3].astype(np.float32)   # 48 kHz -> 16 kHz
                    segs, info = model.transcribe(y16, beam_size=1, vad_filter=False, condition_on_previous_text=False)
                    segs = list(segs)
                    txt = " ".join(s.text.strip() for s in segs).strip()
                    # pure hums ('hmm', 'mm') are not words in any language; anything else heard confidently is flagged
                    conf = [s for s in segs if s.no_speech_prob < 0.5 and s.avg_logprob > -0.8 and any(ch_.isalpha() for ch_ in s.text)
                            and not re.fullmatch(r"[\W_]*h?m+[\W_]*(h?m+[\W_]*)*", s.text.strip().lower())]
                    rows.append({"character": ch, "expr": e, "heard": txt, "lang": info.language,
                                 "confident_speech": bool(conf)})
                    bad += bool(conf)
    res = {"model": name, "grunts": len(rows), "heard_as_words": bad, "rows": rows}
    if out:
        out.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}))
    for r in rows:
        if r["confident_speech"]:
            print("WORD?", r)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
