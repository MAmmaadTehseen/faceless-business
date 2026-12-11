"""lab/explain3d/vendor_sound.py: copy the sound-sprint channel kits into the repo as Ogg Vorbis (2026-12-11).

The kits are built by lab/sound/kit.py on branch claude/sound-sprint (artifact "sound-kits"); every slot's source and
licence is in its kit.json (earshot renders: MIT tool, output free for any use; Openverse items: CC0 / PDM only).
WAVs are ~20 MB per channel, so they are vendored as Ogg Vorbis q5 (same audio, ~10x smaller).

Usage: python lab/explain3d/vendor_sound.py <unzipped sound-kits dir>
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

CHANNELS = ["escapevelocity", "worldinnumbers", "howitworksdrawn", "hiddenpowers", "whereitallbegan", "islamheritage"]
DST = Path(__file__).resolve().parent / "sound"


def main() -> None:
    src = Path(sys.argv[1]) / "kits"
    for c in CHANNELS:
        (DST / c).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / c / "kit.json", DST / c / "kit.json")
        for w in sorted((src / c).glob("*.wav")):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(w), "-ac", "2", "-ar", "48000", "-c:a", "libvorbis",
                            "-q:a", "5", str(DST / c / (w.stem + ".ogg"))], check=True)
        print(c, len(list((DST / c).glob("*.ogg"))))


if __name__ == "__main__":
    main()
