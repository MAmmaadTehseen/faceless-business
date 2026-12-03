"""Render stills and tile them into one small JPEG. Usage: lab/chant/peek.py <id> <name> f1 f2 ..."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build as B  # noqa: E402

data, out = B.load(sys.argv[1])
frames = [int(x) for x in sys.argv[3:]]
paths = B.stills(out, frames)
args = []
for p in paths:
    args += ["-i", str(p)]
chain = "".join(f"[{i}]scale=300:-1[v{i}];" for i in range(len(paths)))
chain += "".join(f"[v{i}]" for i in range(len(paths))) + f"hstack={len(paths)}"
dst = out / "st" / f"{sys.argv[2]}.jpg"
subprocess.run(["ffmpeg", "-y", "-v", "error", *args, "-filter_complex", chain, "-q:v", "3", str(dst)], check=True)
print(dst)
