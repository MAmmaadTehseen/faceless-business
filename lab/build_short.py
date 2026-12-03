"""lab/build_short.py — one-command build of a lab Short.

Usage:
  .venv/bin/python lab/build_short.py <id> [--keep] [--fps=30] [--scale=1]

Pipeline (lab/build plan):
  1. lab/s_<id>.py  must define build(seed) -> dict with:
     paragraphs  list of {text, kind: hook|body|verdict|loop, lead?, tail?}
     cues        list of {t, kind, ...}          (SFX; make_audio.SFX_LEVELS)
     composition  Remotion composition id registered in motion/src/Root.tsx
     props       dict of composition input props (seeded sim values, captions)
     seconds     total render length (audio may be shorter; pad to seam)
  2. make_audio.build_audio()  -> voice.wav, sfx.wav, mix.wav, timings/events
  3. npx remotion render <composition> lab/out/<id>/silent.mp4 1080x1920
  4. mux mix.wav + video, -shortest, faststart
  5. frame0.png (still at frame 0), sheet.jpg (one frame per second),
     hook.jpg (first 3 s at 6 fps), meta written to lab/out/<id>/.

The render is pure: the same seed always produces byte-identical frames.
"""
from __future__ import annotations

import importlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
LAB = REPO / "lab"
OUT = REPO / "lab" / "out"
MOTION = REPO / "motion"
PY = sys.executable


def sh(cmd: list[str], cwd: Path | None = None, timeout: int = 1800) -> str:
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError(
            f"command failed ({p.returncode}): {' '.join(map(str, cmd))}\n"
            f"{(p.stderr or p.stdout)[-3000:]}")
    return p.stdout


def load_spec(id_: str) -> dict:
    sys.path.insert(0, str(REPO))          # import lab.s_<id>
    sys.path.insert(0, str(LAB))           # import make_audio
    mod = importlib.import_module(f"lab.s_{id_}")
    return mod.build()


def render(composition: str, props: dict, out_dir: Path, frames: int, scale: float) -> Path:
    """Render the silent video with npx remotion render."""
    out = out_dir / "silent.mp4"
    props_file = out_dir / "props.json"
    props_file.write_text(json.dumps(props))
    cmd = [
        shutil.which("npx") or "npx", "remotion", "render",
        "src/Root.tsx", composition, str(out),
        f"--props={props_file}",
        # NB: a single-number --frames means "render a still" in Remotion and
        # silently switches to image-sequence mode; always pass a range.
        f"--frames=0-{frames - 1}",
        "--scale", str(scale),
        "--log=error", "--overwrite",
        "--concurrency=4",
    ]
    sh(cmd, cwd=MOTION)
    return out


def mux(video: Path, audio: Path, out: Path) -> Path:
    sh(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(audio),
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
        "-movflags", "+faststart", str(out)])
    return out


def stills(out_dir: Path, final: Path, seconds: float, fps: int) -> None:
    f0 = out_dir / "frame0.png"
    sh(["ffmpeg", "-y", "-v", "error", "-i", str(final), "-vf", "select=eq(n\\,0)",
        "-frames:v", "1", str(f0)])
    # contact sheet: one frame per second, 6 columns
    n = max(1, int(seconds))
    cols = min(6, n)
    rows = (n + cols - 1) // cols
    sh(["ffmpeg", "-y", "-v", "error", "-i", str(final),
        "-vf", f"fps=1,scale=360:-1,tile={cols}x{rows}",
        "-frames:v", "1", str(out_dir / "sheet.jpg")])
    # hook sheet: first 3 s at 6 fps
    sh(["ffmpeg", "-y", "-v", "error", "-i", str(final), "-t", "3",
        "-vf", "fps=6,scale=360:-1,tile=6x3", "-frames:v", "1",
        str(out_dir / "hook.jpg")])


def build(id_: str, scale: float = 1.0) -> Path:
    out_dir = OUT / id_
    out_dir.mkdir(parents=True, exist_ok=True)
    spec = load_spec(id_)
    from make_audio import build_audio  # lab/ is on sys.path

    seed = spec.get("seed", f"{id_}-1")
    audio_meta = build_audio(
        out_dir, spec["paragraphs"], spec.get("cues", []),
        voice=spec.get("voice", "bf_emma"),
        hook_speed=spec.get("hook_speed", 0.94),
        body_speed=spec.get("body_speed", 1.0),
        verdict_speed=spec.get("verdict_speed", 0.95),
        seed=seed, hi_rule=spec.get("hi_rule"))
    # read caption events back and inject into composition props
    events = json.loads((out_dir / "events.json").read_text())
    props = dict(spec.get("props", {}))
    props["captions"] = events
    props["seed"] = seed
    # frame count: audio duration + loop tail, rounded to whole seconds
    fps = spec.get("fps", 30)
    seconds = spec.get("seconds")
    if seconds is None:
        seconds = audio_meta["duration"] + 0.6
    frames = int(round(seconds * fps))
    props["fps"] = fps
    silent = render(spec["composition"], props, out_dir, frames, scale)
    final = mux(silent, out_dir / "mix.wav", out_dir / "final.mp4")
    stills(out_dir, final, frames / fps, fps)
    meta = {"id": id_, "seed": seed, "fps": fps, "frames": frames,
            "seconds": frames / fps, "audio": audio_meta,
            "composition": spec["composition"], "props": props}
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=1)[:100000])
    # timings for the script log
    (out_dir / "script.txt").write_text("\n".join(
        f"[{p['kind']}] {p['text']}" for p in spec["paragraphs"]))
    print(f"built {final} ({frames} frames, {frames/fps:.1f}s, "
          f"{audio_meta['lufs']} LUFS, wpm {audio_meta['wpm_body']})")
    return final


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opts = {a.split("=")[0].lstrip("-"): a.split("=")[1] if "=" in a else "1"
            for a in sys.argv[1:] if a.startswith("--")}
    if not args:
        print(__doc__)
        sys.exit(1)
    build(args[0], scale=float(opts.get("scale", "1")))
