"""lab/explain3d/lux_say.py: speak sentences with LuxTTS (Apache 2.0) in OUR designed "storyteller" voice (round 4 of the
acting Shorts; same engine and reference as lab/broll/lux_say.py on branch claude/ev-sprint, plus a speed per sentence).

The reference clip lab/assets/voices/storyteller.wav was designed with Qwen3-TTS VoiceDesign (no real person is copied;
voice round 4, lux-storyteller). Runs in its own venv (/tmp/luxenv) so LuxTTS's pins never touch the render job's
packages. Writes one 48 kHz mono WAV per sentence: <out>/s<i>.wav.

Usage: /tmp/luxenv/bin/python lab/explain3d/lux_say.py --ref lab/assets/voices/storyteller.wav --items items.json --out dir
items.json: [{"text": "...", "speed": 1.0}, ...]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True)
    ap.add_argument("--items", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ref-text", default="", help="exact transcript of the reference (<= 5 s); replaces LuxTTS's whisper-tiny guess")
    a = ap.parse_args()
    sys.path.insert(0, "/tmp/LuxTTS")
    from zipvoice.luxvoice import LuxTTS
    m = LuxTTS("YatharthS/LuxTTS", device="cpu", threads=4)
    if a.ref_text:   # channel voices (2026-12-13): whisper-tiny mishears designed refs and a wrong prompt transcript skews the pace
        m.transcriber = lambda wav, _t=a.ref_text: {"text": _t}
    enc = m.encode_prompt(a.ref, rms=0.01)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    t0, secs = time.time(), 0.0
    for i, it in enumerate(json.loads(Path(a.items).read_text())):
        w = np.asarray(m.generate_speech(it["text"], enc, num_steps=4, speed=float(it.get("speed", 1.0))), np.float32).reshape(-1)
        sf.write(out / f"s{i}.wav", w, 48000)
        secs += len(w) / 48000
    print(json.dumps({"seconds": round(secs, 2), "rtf": round((time.time() - t0) / max(secs, 1e-6), 2)}), flush=True)


if __name__ == "__main__":
    main()
