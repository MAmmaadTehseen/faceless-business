"""lab/kit/asr.py: transcribe a Short's mix with faster-whisper and diff it against the script.

A cheap pronunciation proxy (rubric A7): if Whisper hears a different word, a listener may too.
Usage: .venv/bin/python lab/kit/asr.py <id>   -> prints the transcript and writes out/<id>/asr.json
Uses only locally cached models (local_files_only); tries small.en, base.en, tiny.en.
"""
import difflib
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def main(sid: str) -> None:
    from faster_whisper import WhisperModel
    out = REPO / "lab" / "out" / sid
    model = None
    for name in ("small.en", "base.en", "tiny.en", "small", "base"):
        try:
            model = WhisperModel(name, device="cpu", compute_type="int8", local_files_only=True)
            break
        except Exception:  # noqa: BLE001
            continue
    if model is None:
        print("no cached whisper model; skipped")
        return
    import subprocess

    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out / "mix.wav"), "-ac", "1", "-ar", "16000",
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    pcm = np.frombuffer(raw, np.float32)
    segs, _ = model.transcribe(pcm, language="en", word_timestamps=False, beam_size=5)
    heard = " ".join(s.text.strip() for s in segs)
    timings = json.loads((out / "timings.json").read_text())
    said = " ".join(t["text"] for t in timings)
    norm = lambda s: re.sub(r"[^a-z0-9' ]", " ", s.lower()).split()  # noqa: E731
    a, b = norm(said), norm(heard)
    sm = difflib.SequenceMatcher(None, a, b)
    diffs = [(" ".join(a[i1:i2]), " ".join(b[j1:j2])) for op, i1, i2, j1, j2 in sm.get_opcodes() if op != "equal"]
    res = {"model": name, "heard": heard, "ratio": round(sm.ratio(), 3), "diffs": diffs}
    (out / "asr.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
