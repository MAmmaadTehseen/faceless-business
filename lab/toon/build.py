"""lab/toon/build.py: episode JSON -> finished wordless Short (1080x1920 MP4) + keyframe sheet + checks. A series with a
landscape "stage" (e.g. leomia) renders final.mp4 as the 1920x1080 episode AND short.mp4, the same scene re-aimed in
portrait; the sheet and checks then use the Short (what is judged and posted first).

Usage:
  .venv/bin/python lab/toon/build.py <series> <episode.json> <out_dir> [all|props|audio|video|sheet]

Outputs in out_dir: props.json, cues.json, mix.wav, silent.mp4, final.mp4, frame0.png, keys/*.png,
sheet_judge.jpg (keyframe contact sheet for the vision judge), checks.json.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
MOTION = REPO / "motion"
sys.path.insert(0, str(HERE))
import engine  # noqa: E402
import sound  # noqa: E402

NPX = shutil.which("npx") or "npx"
FONT = REPO / "assets/fonts/ofl/Poppins-ExtraBold.ttf"


def sh(cmd, cwd=None, timeout=3600) -> str:
    p = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        raise RuntimeError(f"failed: {' '.join(map(str, cmd))[:300]}\n{(p.stderr or p.stdout)[-3000:]}")
    return p.stdout


def key_frames(beats: list[dict], frames: int, events: list | None = None, n_max: int = 16) -> list[tuple[int, str]]:
    """frame 0.5 s (the first second), the big moments (carries, slips, hits, breaks, takes, chases), the middle of
    every beat, the last frame; at most n_max, in time order (events win over beat middles when space runs out)."""
    first = (15, "first second")
    last = (frames - 4, "last frame")
    ev = [(int(t * engine.FPS), lab) for t, lab in (events or [])]
    if len(ev) > n_max - 2:          # a directed episode has more moments than panels: spread them, the ending stays in
        ev = [ev[round(i * (len(ev) - 1) / (n_max - 3))] for i in range(n_max - 2)]
    mids = [(int((b["t0"] + b["t1"]) / 2 * engine.FPS), f"beat {i + 1}") for i, b in enumerate(beats)]
    picked: list[tuple[int, str]] = []

    def free(f):
        return all(abs(f - g) >= 12 for g, _ in picked + [first, last])

    for f, lab in ev + mids:
        f = max(0, min(frames - 1, f))
        if len(picked) < n_max - 2 and free(f):
            picked.append((f, lab))
    return sorted([first] + picked + [last])


def props_step(series: dict, ep: dict, out: Path) -> dict:
    res = engine.compile_episode(ep, series)
    pv = res["props"].pop("cam_v", None)
    (out / "props.json").write_text(json.dumps(res["props"], separators=(",", ":")))
    if pv:   # landscape stage: the vertical Short is the same scene with its own camera (1080x1920 view, not a crop)
        (out / "props_v.json").write_text(json.dumps({**res["props"], "cam": pv, "vw": 1080, "vh": 1920}, separators=(",", ":")))
    (out / "cues.json").write_text(json.dumps(res["cues"], indent=0))
    (out / "beats.json").write_text(json.dumps(res["beats"], indent=1))
    (out / "timeline.json").write_text(json.dumps(res.get("timeline") or [], separators=(",", ":")))
    return res


def audio_step(series: dict, ep: dict, out: Path, res: dict) -> dict:
    seed = sum(map(ord, ep.get("title", "")))
    st = sound.build(res["cues"], series, ep.get("weather") or series["weathers"][0], res["props"]["seconds"], out / "mix.wav", seed,
                     set_key=ep.get("set"), mutes=res.get("mutes"))
    (out / "audio_stats.json").write_text(json.dumps(st, indent=1))
    return st


def video_step(out: Path, frames: int, concurrency: int = 6, props: str = "props.json", name: str = "final") -> float:
    import os
    concurrency = max(1, min(concurrency, os.cpu_count() or 1))   # GitHub runners have 4 cores; Remotion refuses more
    t0 = time.time()
    # TOON_3D=1 (owner 2026-12-11: the cartoon moves to 3D): same props, three.js renderer, software GL on runners
    three = os.environ.get("TOON_3D") == "1"
    comp = "Toon3D" if three else "Toon"
    extra = ["--gl=swangle", "--timeout=120000"] if three else []
    sh([NPX, "remotion", "render", "src/Root.tsx", comp, out / f"silent_{name}.mp4", f"--props={out / props}",
        f"--frames=0-{frames - 1}", f"--concurrency={concurrency}", "--codec=h264", "--crf=18", "--pixel-format=yuv420p",
        "--log=error", "--overwrite", *extra], cwd=MOTION)
    secs = time.time() - t0
    sh(["ffmpeg", "-y", "-v", "error", "-i", out / f"silent_{name}.mp4", "-i", out / "mix.wav", "-map", "0:v", "-map", "1:a",
        "-c:v", "copy", "-af", "alimiter=limit=0.79:level=false:attack=1:release=50", "-c:a", "aac", "-b:a", "192k",
        "-ar", "48000", "-shortest", "-movflags", "+faststart", out / f"{name}.mp4"])
    return round(secs, 1)


def sheet_step(out: Path, beats: list[dict], frames: int, events: list | None = None, video: str = "final.mp4") -> list[tuple[int, str]]:
    """keyframe contact sheet from the final video (what viewers see), 4 columns, labels with time."""
    from PIL import Image, ImageDraw, ImageFont
    ks = key_frames(beats, frames, events, 24 if len(events or []) > 16 else 16)
    kd = out / "keys"
    shutil.rmtree(kd, ignore_errors=True)
    kd.mkdir(exist_ok=True)
    dur = float(sh(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out / video]).strip())
    for f, _ in ks:
        for back in (0, 6, 15, 30):   # a seek right at the end can return nothing: step back a little
            at = max(0.0, min(f / engine.FPS, dur - 0.1) - back / engine.FPS)
            sh(["ffmpeg", "-y", "-v", "error", "-ss", f"{at:.3f}", "-i", out / video, "-frames:v", "1",
                "-vf", "scale=360:640", kd / f"{f:04d}.png"])
            if (kd / f"{f:04d}.png").exists():
                break
    cols = 6 if len(ks) > 16 else 4
    rows = math.ceil(len(ks) / cols)
    W, H = 360, 640
    sheet = Image.new("RGB", (cols * W, rows * H), "white")
    font = ImageFont.truetype(str(FONT), 22) if FONT.exists() else ImageFont.load_default()
    for i, (f, lab) in enumerate(ks):
        im = Image.open(kd / f"{f:04d}.png").convert("RGB")
        d = ImageDraw.Draw(im)
        txt = f"{f / engine.FPS:.1f}s"   # time only: the viewer gets no labels, so neither does the judge
        d.rectangle([0, 0, 12 + d.textlength(txt, font=font), 34], fill=(0, 0, 0))
        d.text((6, 4), txt, fill=(255, 255, 255), font=font)
        sheet.paste(im, ((i % cols) * W, (i // cols) * H))
    k = 1800 / max(sheet.size)
    if k < 1:
        sheet = sheet.resize((round(sheet.width * k), round(sheet.height * k)), Image.LANCZOS)
    sheet.save(out / "sheet_judge.jpg", quality=86)
    shutil.copyfile(kd / f"{ks[0][0]:04d}.png", out / "first_second.png")
    return ks


def checks_step(out: Path, res: dict, st: dict, S: dict | None = None) -> dict:
    """automatic gates (format, length, loudness, motion, no frozen stretch)"""
    import numpy as np
    from PIL import Image
    vid = "short.mp4" if (out / "short.mp4").exists() else "final.mp4"   # the Short is what gets judged and posted first
    pr = json.loads(sh(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate:format=duration",
                        "-of", "json", out / vid]))
    v = next(s for s in pr["streams"] if s["codec_type"] == "video")
    dur = float(pr["format"]["duration"])
    c = {}

    def put(k, ok, val):
        c[k] = {"ok": bool(ok), "value": val}

    put("format_1080x1920", v["width"] == 1080 and v["height"] == 1920, f"{v['width']}x{v['height']}")
    if vid == "short.mp4":   # landscape series: the episode itself must be 1920x1080
        lw = json.loads(sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "json", out / "final.mp4"]))["streams"][0]
        put("episode_1920x1080", lw["width"] == 1920 and lw["height"] == 1080, f"{lw['width']}x{lw['height']}")
    if S and S.get("directed"):   # the talking format the owner approved on 2026-12-14 (42-46 s; writer.LENGTH)
        import writer
        put("length_30_57s", writer.LENGTH[0] - 0.5 <= dur <= writer.LENGTH[1] + 0.5, round(dur, 2))
    else:
        put("length_20_40s", 20 <= dur <= 41, round(dur, 2))
    put("has_audio", any(s["codec_type"] == "audio" for s in pr["streams"]), True)
    put("loudness_-14", abs(st["lufs"] + 14) <= 1.5, st["lufs"])
    put("true_peak", st["true_peak"] <= -1.0, st["true_peak"])
    # motion: no stretch of 3 s or more where the picture does not change (a frozen-looking Short)
    p = res["props"]
    still = 0
    worst = 0
    prev = None
    for f in range(0, p["frames"], 3):
        sig = tuple(round(p["A"][a][k][f], 0) for a in p["A"] for k in ("x", "y", "pose", "expr")) + \
            tuple(round(p["cam"][k][f], 1) for k in ("x", "y", "z")) + \
            tuple((o["k"], (f - o["f0"]) // 12) for o in p.get("ov", []) if o["f0"] <= f < o["f1"] and o["k"] in ("cut", "card", "name"))   # drawn scenes move by themselves
        still = still + 3 if sig == prev else 0
        worst = max(worst, still)
        prev = sig
    put("no_frozen_3s", worst < 90, round(worst / engine.FPS, 2))
    if any(x["k"] == "say" for x in p["fx"]):   # whoever talks is on screen in the vertical Short (visible.py)
        import visible
        pv = out / "props_v.json"
        cam, VW, VH = (json.loads(pv.read_text())["cam"], 1080, 1920) if pv.exists() else (p["cam"], p["width"], p["height"])
        bad = visible.failures(visible.report(p, cam, VW, VH))
        put("speakers_visible", not bad, "; ".join(bad[:3]) or "all")
    if S and S.get("directed") and res.get("timeline"):   # who did what to whom is on screen (clarity.py; 46 Claude rejections 12-14..17)
        import clarity
        import writer
        ep = json.loads((out / "episode.json").read_text()) if (out / "episode.json").exists() else {}
        pv = out / "props_v.json"     # props_step took the vertical camera out of res
        rv = {**res, "props": {**res["props"], "cam_v": json.loads(pv.read_text())["cam"]}} if pv.exists() else res
        bad = clarity.frame_errors(rv, ep, writer.PROP_WORDS) + clarity.script_errors(ep, S)
        put("clear_to_a_stranger", not bad, "; ".join(bad[:4]) or "all")
    # first frame not blank
    im = np.asarray(Image.open(out / "first_second.png").convert("L"), dtype=float)
    put("first_frame_not_blank", im.std() > 12, round(float(im.std()), 1))
    c["_all_ok"] = all(x["ok"] for k, x in c.items() if not k.startswith("_"))
    (out / "checks.json").write_text(json.dumps(c, indent=1))
    return c


def build(series_key: str, ep: dict, out: Path, steps: str = "all", concurrency: int = 6) -> dict:
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    S = engine.load_series(series_key)
    errs = engine.validate(ep, S)
    if errs:
        raise ValueError("episode invalid: " + "; ".join(errs[:6]))
    (out / "episode.json").write_text(json.dumps(ep, indent=1, ensure_ascii=False))
    t0 = time.time()
    import voices
    if voices.lines_of(ep):
        try:
            print("voiced lines:", voices.voice_lines(ep, S, out))
        except ImportError:
            print("::warning::kokoro missing: the lines stay silent (subtitles only)")
    res = props_step(S, ep, out)
    info = {"frames": res["props"]["frames"], "seconds": res["props"]["seconds"]}
    if steps in ("all", "audio"):
        info["audio"] = audio_step(S, ep, out, res)
    if steps in ("all", "video"):
        info["render_seconds"] = video_step(out, res["props"]["frames"], concurrency)
        vid = "final.mp4"
        if (out / "props_v.json").exists():   # landscape episode + its vertical Short
            info["render_seconds_short"] = video_step(out, res["props"]["frames"], concurrency, "props_v.json", "short")
            vid = "short.mp4"
        ks = sheet_step(out, res["beats"], res["props"]["frames"], res.get("events"), vid)
        info["keyframes"] = ks
        st = info.get("audio") or json.loads((out / "audio_stats.json").read_text())
        info["checks"] = checks_step(out, res, st, S)
    info["build_seconds"] = round(time.time() - t0, 1)
    (out / "build.json").write_text(json.dumps(info, indent=1, default=str))
    return info


if __name__ == "__main__":
    s, epf, o, *rest = sys.argv[1:]
    print(json.dumps(build(s, json.loads(Path(epf).read_text()), Path(o), rest[0] if rest else "all"), indent=1, default=str))
