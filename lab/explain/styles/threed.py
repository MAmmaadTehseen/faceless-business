"""3d: Remotion + three.js scenes (claude/motion3d-explain, merged into claude/golive-styles on 2026-12-13).

The renderer is lab/motion3d/explain.py render_style(job): scene plan (lab/explain3d/plan.py, free LunaRoute step
"plan3d" + code rules) -> timeline -> channel sound kit under the shared narration -> one Remotion render of the
Explain3D composition on CPU WebGL (--gl=swangle). There are no human characters in 3D.

3D tells stories of THINGS and its scene library is small (2026-12-13: Apollo/Saturn V, honeybees, the toilet trap,
Earth's water). So the daily engine asks this module BEFORE the topic is chosen:

  topics(channel, used)        topic seeds the library can act (empty: the slot renders classic)
  beat_rules(channel, topic)   prompt text for the script writer: only say what a scene can act, with its cue words
  suits(beats, title, channel) (ok, why): plan.suits_3d on the written beats (free, code only)

A topic or script that does not suit 3D renders in classic (render_with_fallback, logged in result.json style_log).
render_style also refuses (NotFor3D) on its own, so the fallback holds even if the caller skipped suits().

Runtime (GitHub ubuntu-latest, 4 vCPU, one runner, concurrency 4): ~13 min for Escape Velocity, ~27-29 min for the
stage sets (bees, toilet, water) at 30 fps. LAB_STYLE_TIMEOUT_S (default 2400 s) caps it; a timeout means classic.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from styles import LAB, Job, Result, StyleFailed, StyleUnavailable, finish_from_video

NAME = "3d"
ENTRY = LAB / "motion3d" / "explain.py"
PLAN = LAB / "explain3d" / "plan.py"
FUNC = "render_style"

# Topic seeds per channel that the scene library can act from start to end (each matches a checked 3D sample script),
# with a pattern that marks them as already used (lab/explain/used_<channel>.json holds lower-case topics).
SUBJECTS: dict[str, list[tuple[str, str]]] = {
    "escapevelocity": [
        ("Apollo 8 in December 1968: the Saturn V launch, the first crew to circle the Moon ten times, and the Earthrise photo",
         r"apollo 8\b|earthrise"),
        ("Apollo 10 in May 1969: the Saturn V launch, the flight to the Moon and its orbits around it (the 3D scenes show no "
         "landing or lunar module, so the script never mentions them)", r"apollo 10\b"),
    ],
    "hiddenpowers": [
        ("The honeybee waggle dance: how one bee tells the hive the direction and distance of flowers",
         r"waggle|bee dance|honeybee dance"),
        ("How far a honeybee flies from the hive to find flowers: her foraging range in kilometres and the flowers she visits",
         r"forag|how far.*bee|bee.*how far"),
    ],
    "howitworksdrawn": [
        ("Why sewer gas never comes up your toilet: the water that stays in the S-shaped bend of the toilet trap "
         "(Alexander Cumming's 1775 patent)", r"s-bend|s-trap|sewer gas|toilet trap|s-shaped"),
        ("How the Saturn V rocket dropped its stages: engines, separation and the last stage leaving Earth orbit (Apollo 8, 1968)",
         r"stag(e|ing)|saturn v"),
    ],
    "whereitallbegan": [
        ("Where the toilet's S-bend began: Alexander Cumming's 1775 patent for the water-filled S-shaped trap",
         r"cumming|1775|s-bend|s-trap|s-shaped"),
    ],
    "islamheritage": [   # a machine and its buildings only: no people, no religious figures (lab/explain3d/plan.py ONLY_TOPICS)
        ("How a noria (giant wooden water wheel) of Hama, built in 1361, used only the river's current to lift water into an aqueduct "
         "for a mosque and gardens", r"noria|water ?wheel"),
    ],
    "worldinnumbers": [
        ("How much of Earth's water can we drink? All of Earth's water pictured as one hundred glasses: salt, frozen and underground",
         r"earth'?s water|100 glasses|hundred glasses"),
    ],
}


# Seeds whose facts were read on the source page by a person (2026-12-13). They replace the model's own facts for that
# topic; both fact checkers still judge every one, and a doubted fact is dropped, never rewritten.
_ASME = "https://www.asme.org/about-asme/engineering-history/landmarks/241-noria-al-muhammadiyya"
_ASME_PDF = "https://web.archive.org/web/20210423124854if_/https://www.asme.org/wwwasmeorg/media/resourcefiles/aboutasme/who%20we%20are/engineering%20history/landmarks/241-noria-al-muhammadiyya.pdf"
PINNED: dict[str, list[dict]] = {
    r"noria": [
        {"claim": "The noria, a wooden water wheel in Hama, Syria, was built in 1361.", "source_name": "American Society of Mechanical Engineers, Landmark 241", "source_url": _ASME},
        {"claim": "The diameter of the noria's wheel is 21 metres (69 feet).", "source_name": "American Society of Mechanical Engineers, Landmark 241", "source_url": _ASME},
        {"claim": "The river that provides the water the noria raises is also its only source of energy: the current pushes the paddles "
                  "on the rim and turns the wheel.", "source_name": "American Society of Mechanical Engineers, Landmark 241 booklet", "source_url": _ASME_PDF},
        {"claim": "Boxes on the wheel fill with water at the bottom, in the river, and empty into a raised aqueduct at the top.",
         "source_name": "American Society of Mechanical Engineers, Landmark 241 booklet", "source_url": _ASME_PDF},
        {"claim": "On the norias of Hama each box holds between 4 and 12 litres.", "source_name": "American Society of Mechanical Engineers, Landmark 241 booklet", "source_url": _ASME_PDF},
        {"claim": "The noria's aqueduct carried the water to a mosque, a public bath, gardens, houses and fountains.",
         "source_name": "American Society of Mechanical Engineers, Landmark 241 booklet", "source_url": _ASME_PDF},
    ],
}


def _plan_mod():
    if "explain3d_plan" in sys.modules:
        return sys.modules["explain3d_plan"]
    if not PLAN.exists():
        raise StyleUnavailable("lab/explain3d/plan.py is missing")
    spec = importlib.util.spec_from_file_location("explain3d_plan", PLAN)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["explain3d_plan"] = mod
    spec.loader.exec_module(mod)
    return mod


def topics(channel: str, used: list[str] | None = None) -> list[dict]:
    """Unused 3D topic seeds for this channel, best first (format 'any'). Empty when 3D has nothing left to tell."""
    used = [u.lower() for u in (used or [])]
    return [{"topic": t, "format": "any", "style": "3d", "facts": next((f for k, f in PINNED.items() if re.search(k, t, re.I)), None)} for t, sig in SUBJECTS.get(channel, [])
            if not any(re.search(sig, u) for u in used)]


def _cues(rx: str) -> list[str]:
    r"""Readable cue words from a catalogue regex ('\b(launch\w*|lift\w* off)\b' -> ['launch', 'lift off'])."""
    s = re.sub(r"\(\?[!=<][^)]*\)", " ", rx)                 # look-arounds
    s = re.sub(r"\\[bswd][*+?]?|\[\\s\\S\]\*|\.\*|\(\?:|[\^$]", " ", s)
    s = s.replace("'?", "'").replace("?", "").replace("\\", "")
    out = []
    for p in re.split(r"[|()]", s):
        p = re.sub(r"\[[^\]]*\]", "", p)
        p = re.sub(r"\s+", " ", p).strip(" .*+-")
        if len(p) >= 3 and p not in out and p not in ("the", "ing", "ies", "orbit ed", "earth 's", "saw the", "whole"):
            out.append(p)
    return out[:8]


def _on_topic(c: dict, topic: str) -> bool:
    t = topic.replace("100 ", "hundred ").replace("one hundred", "hundred")
    return bool(re.search(c["topic"], topic, re.I) or re.search(c["topic"], t, re.I))


def beat_rules(channel: str, topic: str) -> str:
    """Prompt text for the beats writer: the scenes that exist for this topic and the words that cue each one."""
    pl = _plan_mod()
    rows = []
    for c in pl.CATALOGUE.values():
        if not _on_topic(c, topic):
            continue
        also = f" AND one of: {', '.join(_cues(c['also']))}" if c.get("also") else ""
        where = " [opening question only]" if c.get("only_open") else " [may open]" if c.get("open") else ""
        rows.append(f"- {c['shows']}{where}: the sentence says one of: {', '.join(_cues(c['covers']))}{also}")
    if not rows:
        return ""
    ex = ""
    try:
        sc = json.loads((LAB / "explain3d" / "scripts.json").read_text()).get(channel)
        if isinstance(sc, dict) and _on_topic(next(c for c in pl.CATALOGUE.values() if _on_topic(c, " ".join(sc["narration"]))),
                                              topic):
            ex = ("\nA checked 3D script that every scene could act (its shape, not its facts; use only YOUR checked facts): "
                  + " / ".join(sc["narration"][:-1]))
    except (StopIteration, OSError, ValueError, KeyError):
        ex = ""
    return ("\n\nTHIS SHORT IS A 3D ANIMATION MADE ONLY OF THE SCENES BELOW (no people, faces or astronauts are ever shown). "
            "Every beat except the last must be ACTED by one of these scenes: each beat's say contains one of that scene's "
            "cue words, used in the plain sense of the scene. Never say an event or object no scene shows (no landing, no "
            "moonwalk, no people doing things, no maps). Only the checked facts. Scenes:\n" + "\n".join(rows) + ex)


def suits(beats: list[dict], title: str, channel: str) -> tuple[bool, str]:
    """Free, code-only: can every beat be acted by the 3D library? (lab/explain3d/plan.py suits_3d)"""
    try:
        pl = _plan_mod()
    except StyleUnavailable as e:
        return False, str(e)
    return pl.suits_3d({"title": title, "narration": [str(b.get("say", "")).strip() for b in beats]}, channel)


def acted(beats: list[dict], title: str, channel: str, out: Path) -> tuple[bool, str]:
    """suits() plus the planner's own answer (free LunaRoute step plan3d) BEFORE any render: what would the pictures miss?
    The accepted plan is the one that is rendered; a script changed later (repair round) is planned and asked again."""
    ok, why = suits(beats, title, channel)
    if not ok:
        return ok, why
    pl = _plan_mod()
    work = Path(out) / "plan3d-check"
    work.mkdir(parents=True, exist_ok=True)
    said = [str(b.get("say", "")).strip() for b in beats]
    try:
        got = pl.plan({"title": title, "narration": said}, channel, work, use_llm=bool(os.environ.get("LUNAROUTE_API_KEY")), sample=False)
        (work / "plan_ok.json").write_text(json.dumps({"narration": said, "title": title, "plan": got}))   # render_style uses this very plan
    except pl.NotFor3D as e:
        return False, str(e)
    return True, why


def _module():
    if not ENTRY.exists():
        raise StyleUnavailable("lab/motion3d/explain.py is missing")
    spec = importlib.util.spec_from_file_location("motion3d_explain", ENTRY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, FUNC):
        raise StyleUnavailable(f"lab/motion3d/explain.py has no {FUNC}(job)")
    return mod


def render(job: Job) -> Result:
    mod = _module()
    ok, why = suits(job.data.get("beats") or [], job.data.get("title", ""), job.channel)
    if not ok:   # no render time spent on a script the library cannot act
        raise StyleUnavailable(f"topic does not suit 3D: {why}")
    t0 = time.time()
    v = job.voice()
    work = job.work(NAME)
    r = getattr(mod, FUNC)({"id": job.id, "channel": job.channel, "data": job.data, "look": job.look(),
                            "out": str(work), "voice_wav": str(v["wav"]), "timings": v["timings"],
                            "mix_wav": str(v["mix"]), "plan_ok": str(job.out / "plan3d-check" / "plan_ok.json"), "max_usd": job.max_usd, "fps": 30, "size": [1080, 1920],
                            "timeout_s": max(300.0, job.timeout_s - (time.time() - t0))})
    if r.get("video"):
        video = Path(r["video"])
    elif r.get("silent"):
        video = work / "final.mp4"
        p = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", r["silent"], "-i", str(v["mix"]), "-map", "0:v", "-map", "1:a",
                            "-c:v", "copy", "-af", "alimiter=limit=0.79:level=false:attack=1:release=50",
                            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(video)],
                           capture_output=True, text=True)
        if p.returncode:
            raise StyleFailed(f"mux failed: {p.stderr[-600:]}")
    else:
        raise StyleFailed(f"{FUNC} returned neither video nor silent: {r}")
    if not video.exists():
        raise StyleFailed(f"3d video missing: {video}")
    return finish_from_video(job, video, NAME, {"composition": "Explain3D", **(r.get("meta") or {})}, t0)
