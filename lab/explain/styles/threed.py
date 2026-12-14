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
        ("What Saturn's rings are made of: billions of chunks of ice and rock, how thin the main rings are, and how each ring orbits at its own speed",
         r"saturn'?s rings?|rings of saturn"),
    ],
    "hiddenpowers": [
        ("The honeybee waggle dance: how one bee tells the hive the direction and distance of flowers",
         r"waggle|bee dance|honeybee dance"),
        ("How far a honeybee flies from the hive to find flowers: her foraging range in kilometres and the flowers she visits",
         r"forag|how far.*bee|bee.*how far"),
        ("How synchronous fireflies in the Great Smoky Mountains flash together: the chemicals in the lantern, the burst of flashes and the dark pause",
         r"firefl"),
        ("How a garden spider builds its web: the first silk line across a gap on the breeze, the straight threads and the spiral",
         r"spider"),
    ],
    "howitworksdrawn": [
        ("Why sewer gas never comes up your toilet: the water that stays in the S-shaped bend of the toilet trap "
         "(Alexander Cumming's 1775 patent)", r"s-bend|s-trap|sewer gas|toilet trap|s-shaped"),
        ("How the Saturn V rocket dropped its stages: engines, separation and the last stage leaving Earth orbit (Apollo 8, 1968)",
         r"stag(e|ing)|saturn v"),
        ("How a ballpoint pen writes: the tiny ball that rolls in its socket, the thick ink above it and the line it leaves",
         r"ball ?point|ball ?pen"),
        ("Why a pendulum clock ticks: the falling weight, the swinging pendulum and the rocking lever that lets one tooth of a wheel go at a time",
         r"pendulum"),
    ],
    "whereitallbegan": [
        ("Where the toilet's S-bend began: Alexander Cumming's 1775 patent for the water-filled S-shaped trap",
         r"cumming|1775|s-bend|s-trap|s-shaped"),
        ("Where the ballpoint pen began: Laszlo Biro, the marble and the puddle, the right ink and his 1938 patents",
         r"ball ?point|b[ií]r[oó]"),
        ("Where the pendulum clock began: Galileo's pendulum, and the first pendulum clock by Christiaan Huygens in 1656",
         r"pendulum|huygens"),
    ],
    "islamheritage": [   # a machine and its buildings only: no people, no religious figures (lab/explain3d/plan.py ONLY_TOPICS)
        ("How a noria (giant wooden water wheel) of Hama, built in 1361, used only the river's current to lift water into an aqueduct "
         "for a mosque and gardens", r"noria|water ?wheel"),
        ("How a Persian qanat of Iran brings water from under the hills to dry fields by gravity alone: mother well, sloping tunnel and shafts",
         r"qanat"),
    ],
    "worldinnumbers": [
        ("How much of Earth's water can we drink? All of Earth's water pictured as one hundred glasses: salt, frozen and underground",
         r"earth'?s water|100 glasses|hundred glasses"),
        ("How big Jupiter is next to the Earth: a grape beside a basketball, eleven Earths across, and a day of under ten hours",
         r"jupiter"),
        # not a seed: "how big a cube all the gold ever mined would make". The scenes (gold_*) and pinned facts are ready, but the
        # only source is the World Gold Council, which is not on this channel's source list (channels/worldinnumbers/beliefs.md).
        ("How deep the Challenger Deep in the Mariana Trench is: Mount Everest placed inside it, and the average depth of the ocean",
         r"mariana|challenger deep"),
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
    # read on the pages themselves on 2026-12-14
    r"saturn'?s rings": [
        {"claim": "Saturn's rings are made of billions of small chunks of ice and rock coated with other materials such as dust.",
         "source_name": "NASA", "source_url": "https://science.nasa.gov/saturn/facts/"},
        {"claim": "The ring particles range from dust-sized icy grains to chunks as big as a house, and a few are as large as mountains.",
         "source_name": "NASA", "source_url": "https://science.nasa.gov/saturn/facts/"},
        {"claim": "The vertical height of Saturn's main rings is typically about 10 metres (30 feet).",
         "source_name": "NASA", "source_url": "https://science.nasa.gov/saturn/facts/"},
        {"claim": "Saturn's ring system extends up to 282,000 kilometres (175,000 miles) from the planet.",
         "source_name": "NASA", "source_url": "https://science.nasa.gov/saturn/facts/"},
        {"claim": "Each of Saturn's rings orbits at a different speed around the planet.",
         "source_name": "NASA", "source_url": "https://science.nasa.gov/saturn/facts/"},
        {"claim": "Saturn's rings are thought to be pieces of comets, asteroids or shattered moons, torn apart by Saturn's powerful gravity.",
         "source_name": "NASA", "source_url": "https://science.nasa.gov/saturn/facts/"},
    ],
    r"jupiter": [
        {"claim": "As of 2026, NASA's Jupiter facts page says Jupiter is 11 times wider than Earth.",
         "source_name": "NASA", "source_url": "https://science.nasa.gov/jupiter/jupiter-facts/"},
        {"claim": "In NASA's figures, as of 2026: if Earth were the size of a grape, Jupiter would be about as big as a basketball.",
         "source_name": "NASA", "source_url": "https://science.nasa.gov/jupiter/jupiter-facts/"},
        {"claim": "In NASA's figures, as of 2026: if Jupiter were a hollow shell, 1,000 Earths could fit inside.",
         "source_name": "NASA", "source_url": "https://science.nasa.gov/jupiter/jupiter-facts/"},
        {"claim": "As of 2026, NASA says Jupiter takes about 9.9 hours to spin around once on its axis.",
         "source_name": "NASA", "source_url": "https://science.nasa.gov/jupiter/jupiter-facts/"},
    ],
    r"gold ever mined": [
        {"claim": "As of 2026, the World Gold Council's page says around 222,600 tonnes of gold have been mined throughout history.",
         "source_name": "World Gold Council", "source_url": "https://www.gold.org/goldhub/data/how-much-gold"},
        {"claim": "As of 2026, the World Gold Council says all the gold ever mined, put together, would make a cube of about 22.6 metres on each side.",
         "source_name": "World Gold Council", "source_url": "https://www.gold.org/goldhub/data/how-much-gold"},
        {"claim": "Around two-thirds of all mined gold has been mined since 1950, the World Gold Council says.",
         "source_name": "World Gold Council", "source_url": "https://www.gold.org/goldhub/data/how-much-gold"},
    ],
    r"challenger deep": [
        {"claim": "In NOAA's figures, updated in 2024, the Challenger Deep in the Pacific Ocean's Mariana Trench is 10,935 metres (35,876 feet) deep.",
         "source_name": "NOAA Ocean Exploration", "source_url": "https://oceanexplorer.noaa.gov/ocean-fact/ocean-depth/"},
        {"claim": "The average depth of the ocean is 3,682 metres (12,080 feet), an estimate calculated in 2010 by NOAA and Woods Hole scientists.",
         "source_name": "NOAA Ocean Exploration", "source_url": "https://oceanexplorer.noaa.gov/ocean-fact/ocean-depth/"},
        {"claim": "In NOAA's figures, as of 2026, Mount Everest reaches 8,848 metres (29,029 feet) above sea level at its summit.",
         "source_name": "NOAA National Ocean Service", "source_url": "https://oceanservice.noaa.gov/facts/highestpoint.html"},
    ],
    r"biro|ballpoint pen began": [
        {"claim": "It is said that László Bíró got the idea for his pen from a ball that rolled through a puddle and left a trail on the dry ground.",
         "source_name": "German Patent and Trade Mark Office", "source_url": "https://www.dpma.de/en/explore/milestones/inventions-that-made-history/ballpoint-pen"},
        {"claim": "At that time fountain pens tended to blot and smear.",
         "source_name": "German Patent and Trade Mark Office", "source_url": "https://www.dpma.de/en/explore/milestones/inventions-that-made-history/ballpoint-pen"},
        {"claim": "The ink was the biggest problem: it had to be neither too liquid nor too viscous.",
         "source_name": "German Patent and Trade Mark Office", "source_url": "https://www.dpma.de/en/explore/milestones/inventions-that-made-history/ballpoint-pen"},
        {"claim": "László Bíró applied for patents on his ballpoint pen in several countries in 1938.",
         "source_name": "German Patent and Trade Mark Office", "source_url": "https://www.dpma.de/en/explore/milestones/inventions-that-made-history/ballpoint-pen"},
    ],
    r"huygens": [
        {"claim": "Galileo found that the time of a pendulum's swing is (almost) the same for wide swings and small swings.",
         "source_name": "The Galileo Project, Rice University", "source_url": "https://galileo.library.rice.edu/sci/instruments/pendulum.html"},
        {"claim": "Christiaan Huygens patented a pendulum clock in 1656, which greatly increased the accuracy of time measurement.",
         "source_name": "MacTutor, University of St Andrews", "source_url": "https://mathshistory.st-andrews.ac.uk/Biographies/Huygens/"},
        {"claim": "In a pendulum clock the swinging pendulum rocks a lever called an escapement, which locks and unlocks the wheels driven by a falling weight.",
         "source_name": "Explain That Stuff", "source_url": "https://www.explainthatstuff.com/how-pendulum-clocks-work.html"},
    ],
    r"synchronous fireflies": [
        {"claim": "Fireflies make light by mixing the chemical luciferin with oxygen and the enzyme luciferase in their lanterns, a part of their abdomens.",
         "source_name": "US National Park Service", "source_url": "https://www.nps.gov/grsm/learn/nature/fireflies.htm"},
        {"claim": "The glow of a firefly is a cool light: nearly 100% light with minimal heat.",
         "source_name": "US National Park Service", "source_url": "https://www.nps.gov/grsm/learn/nature/fireflies.htm"},
        {"claim": "The synchronous firefly Photinus carolinus gives five to eight flashes, followed by a dark pause of eight seconds, and then repeats.",
         "source_name": "US National Park Service", "source_url": "https://www.nps.gov/grsm/learn/nature/fireflies.htm"},
        {"claim": "The flashing may first appear random, but as more males join in, their rhythms align.",
         "source_name": "US National Park Service", "source_url": "https://www.nps.gov/grsm/learn/nature/fireflies.htm"},
        {"claim": "The much dimmer females respond during the pauses in the males' flashing.",
         "source_name": "US National Park Service", "source_url": "https://www.nps.gov/grsm/learn/nature/fireflies.htm"},
    ],
    r"garden spider": [
        {"claim": "To start its web, an orb-weaving spider drifts a silk line across a gap on the breeze.",
         "source_name": "Natural History Museum, London", "source_url": "https://www.nhm.ac.uk/discover/spider-webs.html"},
        {"claim": "After strengthening the first line, the spider adds the radial threads and the spiral threads.",
         "source_name": "Natural History Museum, London", "source_url": "https://www.nhm.ac.uk/discover/spider-webs.html"},
        {"claim": "A new web takes the spider about two hours to build.",
         "source_name": "Natural History Museum, London", "source_url": "https://www.nhm.ac.uk/discover/spider-webs.html"},
        {"claim": "When a web is badly damaged or loses its stickiness, the spider rolls the threads into a ball and eats them to recycle the silk, usually every day or two.",
         "source_name": "Natural History Museum, London", "source_url": "https://www.nhm.ac.uk/discover/spider-webs.html"},
    ],
    r"qanat": [
        {"claim": "A Persian qanat is an almost horizontal tunnel that collects water from an underground source.",
         "source_name": "UNESCO World Heritage Centre", "source_url": "https://whc.unesco.org/en/list/1506/"},
        {"claim": "A mother well is sunk to the level of the aquifer, the underground water.",
         "source_name": "UNESCO World Heritage Centre", "source_url": "https://whc.unesco.org/en/list/1506/"},
        {"claim": "Shafts are sunk at regular intervals along the tunnel to remove the dug-out earth and to let in air, and from above they look like craters.",
         "source_name": "UNESCO World Heritage Centre", "source_url": "https://whc.unesco.org/en/list/1506/"},
        {"claim": "The water moves along the tunnel by gravity alone, thanks to its gentle slope.",
         "source_name": "UNESCO World Heritage Centre", "source_url": "https://whc.unesco.org/en/list/1506/"},
        {"claim": "At the exit, channels distribute the water to the farm land.",
         "source_name": "UNESCO World Heritage Centre", "source_url": "https://whc.unesco.org/en/list/1506/"},
        {"claim": "Eleven qanats in Iran represent this system on the UNESCO World Heritage List.",
         "source_name": "UNESCO World Heritage Centre", "source_url": "https://whc.unesco.org/en/list/1506/"},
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
        scs = [json.loads((LAB / "explain3d" / "scripts.json").read_text()).get(channel)]
        scs += [x for x in json.loads((LAB / "explain3d" / "samples.json").read_text()).values() if isinstance(x, dict) and x["channel"] == channel]
        sc = next((x for x in scs if isinstance(x, dict) and any(_on_topic(c, topic) and _on_topic(c, " ".join(x["narration"]))
                                                                 for c in pl.CATALOGUE.values())), None)
        if sc:
            ex = ("\nA checked 3D script that every scene could act (its shape, not its facts; use only YOUR checked facts): "
                  + " / ".join(sc["narration"][:-1]))
    except (StopIteration, OSError, ValueError, KeyError):
        ex = ""
    return ("\n\nTHIS SHORT IS A 3D ANIMATION MADE ONLY OF THE SCENES BELOW (no people, faces or astronauts are ever shown). "
            "Every beat except the last must be ACTED by one of these scenes: each beat's say contains one of that scene's "
            "cue words, used in the plain sense of the scene. Never say an event or object no scene shows (no landing, no "
            "moonwalk, no people doing things, no maps). Only the checked facts, as narrow as the facts say them: no added 'never', "
            "'always' or 'every', no size or comparison a fact does not give, and a distance or width measured from the same place "
            "the fact measures it. A story the facts call a story stays one ('the story goes'), in the title and hook too. Scenes:\n" + "\n".join(rows) + ex)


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
