"""lab/kit/metrics.py: write motion/src/lab/kit/metrics.ts (Poppins ExtraBold advance widths).

The TSX kit sizes every plate from these widths, so text never spills out of its plate.
Poppins has no tabular figures (no 'tnum'); the kit draws numbers in fixed cells instead.
Glyphs missing from the font (play, cross, triangles) are drawn as SVG shapes.

Usage: .venv/bin/python lab/kit/metrics.py
"""
import json
from pathlib import Path

from fontTools.ttLib import TTFont

REPO = Path(__file__).resolve().parents[2]
f = TTFont(REPO / "assets/fonts/ofl/Poppins-ExtraBold.ttf")
cmap, hm, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
chars = [chr(c) for c in range(32, 127)] + list("·–—×−’…")
out = {ch: round(hm[cmap[ord(ch)]][0] / upm, 4) for ch in chars if ord(ch) in cmap}
(REPO / "motion/src/lab/kit/metrics.ts").write_text(
    "// Generated from assets/fonts/ofl/Poppins-ExtraBold.ttf advance widths (em units).\n"
    "// Regenerate with lab/kit/metrics.py.\n"
    f"export const POPPINS_EB: Record<string, number> = {json.dumps(out, ensure_ascii=False)};\n")
print(len(out), "glyphs")
