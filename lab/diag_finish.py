"""One-off: finish the kit test from test10.mp4 (mux + side files + meta)."""
import json
import subprocess
from pathlib import Path

d = Path("lab/out/kit")
subprocess.run(
    ["ffmpeg", "-y", "-v", "error", "-i", str(d / "test10.mp4"),
     "-i", str(d / "mix.wav"), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
     "-shortest", "-movflags", "+faststart", str(d / "final.mp4")], check=True)
subprocess.run(
    ["ffmpeg", "-y", "-v", "error", "-i", str(d / "final.mp4"),
     "-vf", "select=eq(n\\,0)", "-frames:v", "1", str(d / "frame0.png")],
    check=True)
subprocess.run(
    ["ffmpeg", "-y", "-v", "error", "-i", str(d / "final.mp4"),
     "-vf", "fps=1,scale=360:-1,tile=6x2", "-frames:v", "1",
     str(d / "sheet.jpg")], check=True)
subprocess.run(
    ["ffmpeg", "-y", "-v", "error", "-i", str(d / "final.mp4"), "-t", "3",
     "-vf", "fps=6,scale=360:-1,tile=6x3", "-frames:v", "1",
     str(d / "hook.jpg")], check=True)
meta = {"id": "kit", "seed": "kit-1", "fps": 30, "frames": 300,
        "seconds": 10.0, "composition": "TestShort"}
existing = json.loads((d / "meta.json").read_text()) if (d / "meta.json").exists() else {}
existing.update(meta)
(d / "meta.json").write_text(json.dumps(existing))
print("rebuilt final.mp4 + side files from test10.mp4")
