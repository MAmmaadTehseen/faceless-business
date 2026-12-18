"""lab/twice/listen.py <name>: what a speech-to-text model hears in each line of the finished video (report only)."""
import json
import sys
from pathlib import Path

from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio

out = Path(__file__).resolve().parent.parent / "out" / f"twice-{sys.argv[1]}"
m, a = WhisperModel("small", compute_type="int8"), decode_audio(str(out / "final.mp4"), sampling_rate=16000)
for x in json.loads((out / "lines.json").read_text()):
    s, _ = m.transcribe(a[int(max(0, x["start"] - .15) * 16000):int((x["end"] + .2) * 16000)], language=x["lang"], beam_size=5)
    print("HEARD", x["lang"], "|", x["text"], "|", " ".join(q.text.strip() for q in s))
