"""lab/twice/listen.py <name>: what a speech-to-text model hears in each line of the finished video (report only)."""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel

out = Path(__file__).resolve().parent.parent / "out" / f"twice-{sys.argv[1]}"
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", out / "final.mp4", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
m, a = WhisperModel("small", compute_type="int8"), np.frombuffer(raw, np.float32)
for x in json.loads((out / "lines.json").read_text()):
    s, _ = m.transcribe(a[int(max(0, x["start"] - .15) * 16000):int((x["end"] + .2) * 16000)], language=x["lang"], beam_size=5)
    print("HEARD", x["lang"], "|", x["text"], "|", " ".join(q.text.strip() for q in s))
