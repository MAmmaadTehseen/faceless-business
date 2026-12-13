"""lab/explain/styles: the visual styles an explain Short can be rendered in, behind ONE interface.

Topic, facts, fact checks, beats, the judge (>= 75) and publishing stay shared in lab/explain/daily.py. A style only
turns the checked Short into pictures:

    render(job: Job) -> Result          # final.mp4 + contact sheet + automatic checks, all inside job.out

Job (what every style gets): the checked data file (title, beats with `say` + typed visuals, facts, sources), the
channel look (channel.json: accent, bg, fonts, voice), the shared narration (Kokoro, word timings, re-voiced for
speed by lab/explain/build.py `audio`, so every style speaks with the channel's own voice) and a budget.
Result (what every style returns, in job.out): final.mp4 (1080x1920, 30 fps, AAC), sheet.jpg (1 frame/s contact
sheet), sheet_judge.jpg + frame0_judge.jpg (for the shared judge), checks.json (automatic gates, `_all_ok`).

Styles:  classic   the current Explain look (lab/explain/build.py all)                       always available
         cartoon   classic + acting scenes (lab/explain/acting.py plan, Explain composition)   merged 2026-12-11
         pictures  AI pictures + depth parallax (lab/broll/make_anim.py, Broll composition)     from claude/ev-sprint
         3d        Remotion/three.js scenes (lab/motion3d/explain.py render_style)             stub until merged

render_with_fallback(): a style that is unavailable, crashes, times out or fails its automatic checks is replaced by
classic for that slot, and the reason is logged in result.json (`style_log`); nothing is skipped silently.
"""
from __future__ import annotations

import dataclasses
import importlib
import json
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPLAIN = HERE.parent
LAB = EXPLAIN.parent
REPO = LAB.parent

ADAPTERS = {"classic": "classic", "cartoon": "cartoon", "pictures": "pictures", "3d": "threed"}


class StyleUnavailable(RuntimeError):
    """The style's code is not on this branch yet (or its dependencies are missing): use classic."""


class StyleFailed(RuntimeError):
    """The style ran but did not produce a usable video."""


@dataclasses.dataclass
class Job:
    id: str                      # data id: lab/explain/<id>.json
    channel: str
    data: dict                   # the checked Short (title, beats, facts, sources, icons ...)
    cfg: dict                    # channel.json (look: style.accent/bg/fonts, voice)
    out: Path                    # lab/out/explain-<id>: final.mp4 etc. must end up here
    max_usd: float = 0.60
    timeout_s: float = 2400

    @property
    def data_file(self) -> Path:
        return EXPLAIN / f"{self.id}.json"

    def work(self, style: str) -> Path:
        """A style's own scratch folder (its model calls log to <work>/costs.json, merged by the caller)."""
        p = self.out / f"style-{style}"
        p.mkdir(parents=True, exist_ok=True)
        return p

    def save_data(self) -> None:
        self.data_file.write_text(json.dumps(self.data, indent=1, ensure_ascii=False))

    def build(self, cmd: str, timeout: float | None = None) -> subprocess.CompletedProcess:
        """lab/explain/build.py <id> <cmd> (validate | audio | video | all)."""
        self.save_data()
        return subprocess.run([sys.executable, str(EXPLAIN / "build.py"), self.id, cmd], capture_output=True, text=True,
                              timeout=timeout or self.timeout_s)

    def voice(self) -> dict:
        """The shared narration: runs build.py <id> audio once (Kokoro channel voice, free speed fixes) and returns
        {"wav": pure voice 24 kHz, "timings": [{id, text, start, end, words: [{text, start, end}]}], "stats": {...},
        "mix": voice + classic SFX 48 kHz}."""
        p = self.build("audio", timeout=1200)   # always re-run: the repair round changes the script (Kokoro is cached)
        if p.returncode:
            raise StyleFailed(f"shared voice failed: {(p.stderr or p.stdout)[-800:]}")
        timings = json.loads((self.out / "timings.json").read_text())
        wav = None
        for j in sorted((self.out / "voice_cache").glob("*.json"), key=lambda q: q.stat().st_mtime, reverse=True):
            if json.loads(j.read_text()) == timings and j.with_suffix(".wav").exists():
                wav = j.with_suffix(".wav")
                break
        if wav is None:
            raise StyleFailed("shared voice: no cached wav matches timings.json")
        return {"wav": wav, "timings": timings, "stats": json.loads((self.out / "audio_stats.json").read_text()),
                "mix": self.out / "mix.wav"}

    def look(self) -> dict:
        st = self.cfg.get("style") or {}
        hx = lambda c: "#" + "".join(f"{int(x):02X}" for x in c)  # noqa: E731
        return {"accent": hx(st.get("accent", [34, 211, 238])), "bg": hx(st.get("bg", [10, 14, 20])),
                "fonts": st.get("fonts") or {}, "channel_name": self.cfg.get("name", self.channel),
                "voice": (self.cfg.get("voice") or {}).get("kokoro")}


@dataclasses.dataclass
class Result:
    style: str
    video: Path
    checks: dict
    seconds: float
    meta: dict = dataclasses.field(default_factory=dict)

    @property
    def checks_ok(self) -> bool:
        return bool(self.checks.get("_all_ok"))


def adapter(style: str):
    if style not in ADAPTERS:
        raise StyleUnavailable(f"unknown style {style!r}")
    return importlib.import_module(f"styles.{ADAPTERS[style]}")


def _merge_costs(job: Job, style: str, cli) -> None:
    """Model calls a style made on its own Client go into the run's costs.json (budget and lab_budget log)."""
    f = job.out / f"style-{style}" / "costs.json"
    if cli is None or not f.exists():
        return
    try:
        rows = json.loads(f.read_text())
    except ValueError:
        return
    cli.log += [{**r, "step": r.get("step", "?"), "style": style} for r in rows]
    cli._save()
    f.unlink()


def _clean_outputs(out: Path) -> None:
    for n in ("final.mp4", "silent.mp4", "sheet.jpg", "sheet_judge.jpg", "frame0.png", "frame0_judge.jpg", "checks.json"):
        (out / n).unlink(missing_ok=True)


def render_with_fallback(style: str, job: Job, res: dict, cli=None) -> Result:
    """Render in `style`; on unavailable / crash / timeout / failed checks re-render in classic (logged in
    res["style_log"]). Classic failures are returned as they are (the shared repair round handles them)."""
    log = res.setdefault("style_log", [])
    tried = [style] if style == "classic" else [style, "classic"]
    last: Result | None = None
    for s in tried:
        t0 = time.time()
        entry = {"style": s, "at": time.strftime("%H:%M:%S", time.gmtime())}
        try:
            mod = adapter(s)
            _clean_outputs(job.out)
            r = mod.render(job)
            entry.update({"ok": r.checks_ok, "seconds": round(time.time() - t0, 1),
                          "checks_failed": {k: v.get("value") for k, v in r.checks.items()
                                            if not k.startswith("_") and isinstance(v, dict) and not v.get("ok")}})
            last = r
            if r.checks_ok or s == "classic":
                log.append(entry)
                _merge_costs(job, s, cli)
                return r
            entry["fallback"] = "automatic checks failed in this style"
        except subprocess.TimeoutExpired as e:
            entry.update({"ok": False, "seconds": round(time.time() - t0, 1), "fallback": f"timeout after {e.timeout:.0f} s"})
        except StyleUnavailable as e:
            entry.update({"ok": False, "fallback": f"unavailable: {e}"})
        except Exception as e:   # noqa: BLE001  any crash in a style means classic for this slot
            if s == "classic":
                raise
            entry.update({"ok": False, "seconds": round(time.time() - t0, 1),
                          "fallback": f"{type(e).__name__}: {str(e)[:600]}", "trace": traceback.format_exc()[-1500:]})
        _merge_costs(job, s, cli)
        log.append(entry)
        print(f"style {s}: {entry.get('fallback')} -> classic", flush=True)
        job.data.pop("acting", None)   # classic never carries another style's scene plan
    if last is None:
        raise StyleFailed("no style produced a video")
    return last


def finish_from_video(job: Job, video: Path, style: str, extra_meta: dict | None = None, t0: float | None = None) -> Result:
    """For styles that render outside the Explain composition: copy the video into job.out, make the contact sheet
    and judge images, and run the generic automatic checks (styles/checks.py)."""
    from styles import checks as gen
    final = job.out / "final.mp4"
    if Path(video).resolve() != final.resolve():
        shutil.copyfile(video, final)
    c = gen.run(job, final)
    return Result(style, final, c, round(time.time() - (t0 or time.time()), 1), extra_meta or {})
