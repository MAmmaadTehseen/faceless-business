"""lab/kit/build.py: one-command build of a lab Short from its spec lab/s_<id>.py.

Usage:
  .venv/bin/python lab/kit/build.py <id> audio            # TTS (cached), schedule, SFX, mix, props.json
  .venv/bin/python lab/kit/build.py <id> stills 0 90 450  # quick PNG stills from props.json -> out/<id>/st/
  .venv/bin/python lab/kit/build.py <id> video            # full render + mux + side files + checks
  .venv/bin/python lab/kit/build.py <id> all              # audio, then video

Spec contract (lab/s_<id>.py): ID, COMPOSITION, VOICE, SEED, paragraphs(), SUBS, schedule(timings)
-> {props, cues, frames, checks}, META, optional text_rects(props), optional THUMB_FRAME.
Outputs in lab/out/<id>/: final.mp4, frame0.png, cover.png (2160x3840), hook.jpg, sheet.jpg,
script.txt, meta.json, props.json, timings.json, mix.wav, checks.json.
"""
from __future__ import annotations

import os
import hashlib
import importlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

REPO = Path(__file__).resolve().parents[2]
LAB = REPO / "lab"
MOTION = REPO / "motion"
sys.path[:0] = [str(LAB), str(LAB / "kit")]
import audio  # noqa: E402

NPX = shutil.which("npx") or "npx"


def sh(cmd, cwd=None, timeout=7200):
    p = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        raise RuntimeError(f"failed: {' '.join(map(str, cmd))}\n{(p.stderr or p.stdout)[-4000:]}")
    return p.stdout


def cap_width_fn(size=80, gap=30, pad=12):
    """Caption width as drawn by kit/text.tsx Captions: words + fixed gaps + the box padding."""
    from PIL import ImageFont
    font = ImageFont.truetype(str(REPO / "assets/fonts/ofl/Poppins-ExtraBold.ttf"), size)
    return lambda words: sum(font.getlength(w) for w in words) + gap * (len(words) - 1) + 2 * pad


def build_audio(spec, out: Path) -> dict:
    paras = spec.paragraphs()
    # bump VOICE_VERSION whenever audio.build_voice changes how it cuts or joins audio
    VOICE_VERSION = "trim-energy-2-sentences"
    key = hashlib.sha256(json.dumps([spec.VOICE, paras, VOICE_VERSION], sort_keys=True).encode()).hexdigest()[:16]
    cache = out / "voice_cache"
    cache.mkdir(parents=True, exist_ok=True)
    if (cache / f"{key}.json").exists():
        timings = json.loads((cache / f"{key}.json").read_text())
        v24, _ = sf.read(cache / f"{key}.wav", dtype="float32")
    else:
        v24, timings = audio.build_voice(paras, spec.VOICE)
        sf.write(cache / f"{key}.wav", v24, audio.TTS_RATE)
        (cache / f"{key}.json").write_text(json.dumps(timings, indent=1))
    sch = spec.schedule(timings)
    props = sch["props"]
    cap = getattr(spec, "CAP", {"size": 80})
    events = audio.caption_events(timings, getattr(spec, "SUBS", None), width_fn=cap_width_fn(cap["size"], cap.get("gap", 30), cap.get("pad", 12)))
    props["captions"] = events
    total = sch["frames"] / spec.FPS
    sfx = audio.sfx_track(sch["cues"], total)
    ln = audio.mix(v24, sfx, total, out / "mix.wav")
    ids = [p["id"] for p in paras]
    body_ids = [i for i in ids if i not in ("verdict",)]
    # planned dramatic pauses (a paragraph `lead` >= 0.3 s) are checked separately (<= 0.9 s)
    planned = tuple(p["id"] for p in paras if float(p.get("lead", 0)) >= 0.3) or ("verdict",)
    stats = {"lufs": ln["I"], "true_peak": ln["TP"], "seconds": round(total, 2), "frames": sch["frames"],
             "words": sum(len(t["words"]) for t in timings),
             "wpm_all": audio.wpm(timings, ids), "wpm_body": audio.wpm(timings, body_ids),
             "speech_start": timings[0]["words"][0]["start"],
             "max_pause_excl_verdict_gap": audio.max_pause(timings, skip_before=planned),
             "planned_pauses": audio.pauses_before(timings, planned),
             **sch["checks"]}
    (out / "timings.json").write_text(json.dumps(timings, indent=1))
    (out / "props.json").write_text(json.dumps(props))
    (out / "cues.json").write_text(json.dumps(sch["cues"], indent=1))
    (out / "audio_stats.json").write_text(json.dumps(stats, indent=1))
    lines = []
    for t in timings:
        lines.append(f"[{t['id']} {t['start']:.2f}-{t['end']:.2f}s] {t['text']}")
    (out / "script.txt").write_text(
        f"{spec.META['title']}\nvoice {spec.VOICE} (Kokoro), {stats['words']} words, {stats['seconds']} s, "
        f"{stats['wpm_all']} wpm\n\n" + "\n".join(lines) + "\n\nOn-screen numbers are digits; the TTS text spells them out.\n")
    print(json.dumps(stats, indent=1))
    return stats


def stills(spec, out: Path, frames: list[int], scale: float = 0.5, extra: dict | None = None) -> list[Path]:
    props = json.loads((out / "props.json").read_text())
    props.update(extra or {})
    pf = out / "props_still.json"
    pf.write_text(json.dumps(props))
    st = out / "st"
    st.mkdir(exist_ok=True)
    paths = []
    for fr in frames:
        p = st / f"f{fr:04d}.png"
        sh([NPX, "remotion", "still", "src/Root.tsx", spec.COMPOSITION, p, f"--props={pf}", f"--frame={fr}",
            f"--scale={scale}", "--log=error", "--overwrite"], cwd=MOTION)
        paths.append(p)
    return paths


def video(spec, out: Path, concurrency: int = min(6, os.cpu_count() or 2)) -> None:
    props = json.loads((out / "props.json").read_text())
    n = props["frames"]
    silent = out / "silent.mp4"
    t0 = time.time()
    sh([NPX, "remotion", "render", "src/Root.tsx", spec.COMPOSITION, silent, f"--props={out / 'props.json'}",
        f"--frames=0-{n - 1}", f"--concurrency={concurrency}", "--codec=h264", "--crf=16",
        "--pixel-format=yuv420p", "--log=error", "--overwrite"], cwd=MOTION)
    render_s = time.time() - t0
    final = out / "final.mp4"
    sh(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", out / "mix.wav", "-map", "0:v", "-map", "1:a",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", final])
    # frame 0 = the cover frame in the feed (exact still, full size)
    sh([NPX, "remotion", "still", "src/Root.tsx", spec.COMPOSITION, out / "frame0.png", f"--props={out / 'props.json'}",
        "--frame=0", "--log=error", "--overwrite"], cwd=MOTION)
    # custom thumbnail 2160x3840 at the most divergent pre-turn state
    tp = dict(props)
    tp["mode"] = "thumb"
    (out / "props_thumb.json").write_text(json.dumps(tp))
    sh([NPX, "remotion", "still", "src/Root.tsx", spec.COMPOSITION, out / "cover.png", f"--props={out / 'props_thumb.json'}",
        f"--frame={props['thumbFrame']}", "--scale=2", "--log=error", "--overwrite"], cwd=MOTION)
    secs = n / spec.FPS
    cols = 6
    rows = int(np.ceil(int(secs) / cols))
    sh(["ffmpeg", "-y", "-v", "error", "-i", final, "-vf",
        f"fps=1,scale=270:-1,drawtext=fontfile={REPO / 'assets/fonts/ofl/Poppins-ExtraBold.ttf'}:"
        "text='%{pts\\:hms}':x=8:y=8:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.6,"
        f"tile={cols}x{rows}", "-frames:v", "1", "-q:v", "3", out / "sheet.jpg"])
    sh(["ffmpeg", "-y", "-v", "error", "-i", final, "-t", "3", "-vf", "fps=6,scale=270:-1,tile=6x3",
        "-frames:v", "1", "-q:v", "3", out / "hook.jpg"])
    stats = json.loads((out / "audio_stats.json").read_text())
    stats["render_seconds"] = round(render_s, 1)
    stats["render_s_per_frame"] = round(render_s / n, 3)
    write_meta(spec, out, stats)
    import check
    res = check.run(spec, out)
    print(json.dumps(res, indent=1))


def write_meta(spec, out: Path, stats: dict | None = None) -> None:
    if stats is None:
        old = json.loads((out / "meta.json").read_text()) if (out / "meta.json").exists() else {}
        stats = old.get("build") or json.loads((out / "audio_stats.json").read_text())
    meta = {"id": spec.ID, **spec.META, "ships": "H1", "voice": spec.VOICE, "seed": spec.SEED,
            "fps": spec.FPS, "size": [1080, 1920], "build": stats}
    (out / "meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))


def main():
    sid, cmd, *rest = sys.argv[1:]
    spec = importlib.import_module(f"s_{sid}")
    out = LAB / "out" / sid
    out.mkdir(parents=True, exist_ok=True)
    if cmd in ("audio", "all"):
        build_audio(spec, out)
    if cmd == "stills":
        scale = 0.5
        fr = []
        for r in rest:
            if r.startswith("--scale="):
                scale = float(r.split("=")[1])
            else:
                fr.append(int(r))
        for p in stills(spec, out, fr, scale):
            print(p)
    if cmd in ("video", "all"):
        video(spec, out)
    if cmd == "meta":
        write_meta(spec, out)
    if cmd == "check":
        import check
        print(json.dumps(check.run(spec, out), indent=1))


if __name__ == "__main__":
    main()
