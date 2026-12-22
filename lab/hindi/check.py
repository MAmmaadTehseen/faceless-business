"""lab/hindi/check.py: does a Hindi recogniser hear the script in each take? (faster-whisper large-v3-turbo, MIT)
Adds heard text, character error rate and the longest pause to out/hv/<name>.json and makes an mp3 for listening."""
import json
import re
import subprocess
import unicodedata
from pathlib import Path

import numpy as np
import soundfile as sf
from faster_whisper import WhisperModel

OUT = Path(__file__).resolve().parent.parent.parent / "out/hv"


def norm(s):
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if c != "\u093c")              # nukta: ज़ = ज for the comparison
    s = unicodedata.normalize("NFC", s).replace("ँ", "ं")
    return re.sub(r"[^\u0900-\u097F]", "", s)


def cer(a, b):
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        q = [i]
        for j, y in enumerate(b, 1):
            q.append(min(p[j] + 1, q[-1] + 1, p[j - 1] + (x != y)))
        p = q
    return p[-1] / max(1, len(a))


def main():
    """Each spoken line is recognised on its own (a 30 s take in one pass made the recogniser skip the middle)."""
    model = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")
    table = []
    for wav in sorted(OUT.glob("*.wav")):
        meta = json.loads(wav.with_suffix(".json").read_text())
        a, sr = sf.read(wav, dtype="float32")
        heard = []
        for ln in meta["lines"]:
            cut = a[max(0, int((ln["start"] - 0.1) * sr)):int((ln["end"] + 0.15) * sr)]
            cut16 = np.interp(np.arange(0, len(cut), sr / 16000), np.arange(len(cut)), cut).astype(np.float32)
            segs, _ = model.transcribe(cut16, language="hi", beam_size=5, vad_filter=False, condition_on_previous_text=False)
            ln["heard"] = " ".join(s.text.strip() for s in segs)
            ln["cer"] = round(cer(norm(ln["text"]), norm(ln["heard"])), 3)
            heard.append(ln["heard"])
        want = " ".join(x["text"] for x in meta["lines"])
        h = sr // 100
        r = np.sqrt((a[:len(a) // h * h].reshape(-1, h) ** 2).mean(1))
        quiet, run, longest = r < 0.05 * np.percentile(r, 95), 0, 0
        for q in quiet:
            run = run + 1 if q else 0
            longest = max(longest, run)
        meta.update(heard=" ".join(heard), cer=round(cer(norm(want), norm(" ".join(heard))), 3), worst_line=max(meta["lines"], key=lambda x: x["cer"])["id"],
                    worst_cer=max(x["cer"] for x in meta["lines"]), longest_pause_s=longest / 100)
        wav.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(wav), "-b:a", "128k", str(wav.with_suffix(".mp3"))], check=True)
        table.append((meta["cer"], wav.stem, meta["worst_line"], meta["worst_cer"], meta["wpm"], meta["longest_pause_s"]))
        print(wav.stem, "cer", meta["cer"], "| worst", meta["worst_line"], meta["worst_cer"], "|", " / ".join(heard), flush=True)
    for row in sorted(table):
        print(row)


if __name__ == "__main__":
    main()
