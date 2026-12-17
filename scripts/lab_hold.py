"""Hold mode for the daily lab Shorts (owner-approved 2026-12-11, while the Anthropic account has no credit).

  python scripts/lab_hold.py env --style chant|explain          # hold on? -> LAB_HOLD=1 + free-model routes into $GITHUB_ENV
  python scripts/lab_hold.py bundle --channel KEY --style S --rid RID --run RUN --review N --out held
  python scripts/lab_hold.py mark --run RUN --channel KEY [--status posted]

Hold mode is on when the repo Actions variable LAB_HOLD_MODE is "true" (passed in as env LAB_HOLD_MODE) or the
Supabase setting lab_hold_mode is JSON true. Then every step that lab/kit/llm_config.json routes to anthropic runs on
LunaRoute (zero marginal cost) with the routes below, the checks and the judge keep their thresholds (judge >= 75, no
blocking items, both fact checkers must agree), and a Short that passes is NOT posted: it is bundled for the owner
(artifact held-<channel>-<run id>) and recorded in setting lab_held. publish-held.yml posts an approved one.
Stdlib + supabase only.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

# Free routes for the steps llm_config.json sends to anthropic. Vision judge: muse-spark-open was the only free model
# that blocked dead-frame renders in the lab/gates study (0 of 32 passed) and needs an 8,000-token ceiling. Ten Tongues
# translation verify: muse-spark-open, 8,000 tokens, one retry (lab/gates tt_* retry study: 0.2% missed, 1.5% flagged).
TEXT = "lunaroute:glm-5.3"
ROUTES = {
    "explain": {"verify": TEXT, "facts": TEXT, "picture": TEXT, "hook": TEXT, "title": TEXT, "repair": TEXT,
                "beats_fb": TEXT, "icon_fb": TEXT, "topic_fb": TEXT, "judge": "lunaroute:muse-spark-open"},
    "chant": {"verify": "lunaroute:muse-spark-open", "facts": TEXT, "picture": TEXT, "hook": TEXT, "title": TEXT,
              "repair": TEXT, "beats_fb": TEXT, "icon_fb": TEXT, "topic_fb": TEXT, "judge": "lunaroute:muse-spark-open"},
}
# Vote panels (lab/kit/llm.py LAB_STEP_PANEL_<STEP>, zero-reject sprint 2026-12-17): every listed model answers and the
# replies merge strictly (a fact passes only if every vote agrees; a judge keeps its lowest score and every blocking item).
# All 4 human-rejected Shorts of 12-16/17 came from hold runs where one free model passed wrong facts or a misleading
# chart. Explain verify: glm-5.3 + deepseek-4.1-flash (best free list-level false passes, 10/90, and 32/32 wrong numbers
# caught in the lab/gates study; its failures there were the 3,000-token cap, now 16,000); verify2 (glm-5.3-flash) still
# runs first, so a fact needs three free models. Explain judge: muse-spark-open twice (repeat consistency only 85%: the
# same Short scored 42 and 86). Ten Tongues keeps one muse verify and one judge (11 of 12 passed since 12-16 and the
# translation study found no better pair). The first model listed decides alone if the others fail; lab code without
# panel support ignores these lines and uses ROUTES.
PANELS = {
    "explain": {"verify": f"{TEXT},lunaroute:deepseek-4.1-flash",
                "judge": "lunaroute:muse-spark-open,lunaroute:muse-spark-open"},
    "chant": {},
}
# Token floors (raise only) and retries per step. Thinking is disabled for every overridden lunaroute step (lab/kit/llm.py),
# as in the studies. Verify 16,000: the 10-language muse verify overflowed 8,000 four times in 12-16/17 hold runs.
MAX_TOKENS = {"judge": 12000, "verify": 16000, "facts": 5000, "picture": 9000, "hook": 1500, "title": 2500,
              "repair": 9000, "beats_fb": 9000, "icon_fb": 9000, "topic_fb": 4000, "pick": 3000}
RETRIES = {"judge": 2, "verify": 2, "pick": 1}
# Busy-gateway waits for every step (lab/kit/llm.py caps each at 180 s, adds up to 25% jitter, honours Retry-After):
# the 12-15 hold runs lost 13 slots to LunaRoute 429 "Rate exceeded" with 3 jobs + retries at once.
BACKOFF = "30,90,180,180"
PAID_GATES = ("verify", "judge")   # pick is free GLM already; it overflowed 600 tokens in the first hold test


def client():
    from supabase import create_client
    return create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])


def setting(sb, key, default):
    rows = sb.table("settings").select("value").eq("key", key).execute().data
    if not rows:
        return default
    v = rows[0]["value"]
    try:
        return json.loads(v) if isinstance(v, str) else v
    except ValueError:
        return v


def hold_on() -> bool:
    if os.environ.get("LAB_HOLD_MODE", "").strip().lower() == "true":
        return True
    try:
        return setting(client(), "lab_hold_mode", False) is True
    except Exception as e:  # noqa: BLE001 - unreadable setting: the variable alone decides
        print(f"::warning::lab_hold_mode setting not readable ({type(e).__name__}); using the Actions variable only")
        return False


def cmd_env(style: str, free: bool = False) -> int:
    """free: a free retry (scripts/lab_retry.py) uses the same free routes but posts a passing Short as usual. Real hold
    mode always wins, so nothing is posted while it is on."""
    hold = hold_on()
    if not hold and not free:
        print("hold mode off: normal routes, normal posting")
        return 0
    lines = ["LAB_HOLD=1"] if hold else ["LAB_FREE=1"]
    keep = () if hold else PAID_GATES   # free retry: the safety gates keep their normal Claude routes
    lines += [f"LAB_STEP_{step.upper()}={spec}" for step, spec in ROUTES[style].items() if step not in keep]
    lines += [f"LAB_STEP_MAX_TOKENS_{step.upper()}={n}" for step, n in MAX_TOKENS.items() if step not in keep]
    lines += [f"LAB_STEP_RETRIES_{step.upper()}={n}" for step, n in RETRIES.items() if step not in keep]
    lines += [f"LAB_STEP_PANEL_{step.upper()}={spec}" for step, spec in PANELS[style].items() if step not in keep]
    lines.append(f"LAB_BACKOFF_S={BACKOFF}")
    print("::notice::HOLD MODE: free models for the paid steps; a Short that passes is held for owner review, not posted"
          if hold else "::notice::FREE RETRY: free models except the Claude fact check and final judge; a Short that passes is posted as usual")
    print("\n".join(lines))
    if os.environ.get("GITHUB_ENV"):
        with open(os.environ["GITHUB_ENV"], "a") as f:
            f.write("\n".join(lines) + "\n")
    return 0


def review_text(channel: str, style: str, d: dict, res: dict, publish: dict) -> str:
    judge = res.get("judge") or {}
    out = [f"# Held Short: {channel} ({style})", "", f"Title: {d.get('title', '')}", "", "## Description", "",
           d.get("description", ""), "", "Hashtags: " + " ".join(d.get("hashtags", [])), ""]
    if style == "explain":
        out += ["## Narration", ""] + [b.get("say", "") for b in d.get("beats", []) if isinstance(b, dict) and b.get("say")]
        out += ["", "## Checked facts", ""] + [f"- {f.get('claim', '')} ({f.get('source_name', '')}: {f.get('source_url', '')})"
                                                for f in d.get("facts", [])]
        if d.get("quran"):
            out += ["", "Quran: " + json.dumps(d["quran"], ensure_ascii=False)]
    else:
        out += [f"## Word: {d.get('word', '')}", ""] + [
            f"- {L.get('name', L.get('code', ''))}: {L.get('native', '')} ({L.get('guide', '')})" for L in d.get("languages", [])]
        if d.get("script"):
            out += ["", "## Narration", "", str(d["script"])]
    out += ["", "## Fact / translation checks", "", "```json",
            json.dumps(res.get("fact_checks") or res.get("checks") or [], indent=1, ensure_ascii=False), "```",
            "", f"## Judge (score {judge.get('score')}, pass needs >= 75 and no blocking items)", "", "```json",
            json.dumps(judge, indent=1, ensure_ascii=False), "```", "", "## Publish (what publish-held.yml runs)", "",
            "```", "PYTHONPATH=. python scripts/publish_lab_short.py " + " ".join(publish["args"]), "```", ""]
    return "\n".join(out)


def cmd_bundle(a) -> int:
    src = Path("lab-src/lab/out") / f"{a.style}-{a.rid}"
    data_src = Path("lab-src/lab") / a.style / f"{a.rid}.json"
    dst = Path(a.out)
    (dst / "lab" / a.style).mkdir(parents=True, exist_ok=True)
    for name in ("final.mp4", "result.json", "costs.json", "checks.json", "sheet.jpg", "sheet_judge.jpg", "frame0.png",
                 "frame0_judge.jpg"):
        if (src / name).exists():
            shutil.copyfile(src / name, dst / name)
    shutil.copyfile(data_src, dst / "lab" / a.style / data_src.name)   # path keeps /<style>/ for publish_lab_short
    # 1-frame-per-second contact sheet of the final video (up to 64 s)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(dst / "final.mp4"), "-vf",
                    "fps=1,scale=180:-2,tile=8x8:padding=4", "-frames:v", "1", str(dst / "contact_1fps.jpg")], check=False)
    d = json.loads(data_src.read_text())
    res = json.loads((src / "result.json").read_text())
    publish = {"channel": a.channel, "style": a.style, "rid": a.rid, "review_first": int(a.review),
               "args": ["--channel", a.channel, "--video", "final.mp4", "--data", f"lab/{a.style}/{data_src.name}",
                        "--result", "result.json", "--review-first", str(a.review)]}
    (dst / "publish_args.json").write_text(json.dumps(publish, indent=1))
    (dst / "review.md").write_text(review_text(a.channel, a.style, d, res, publish))
    name = f"held-{a.channel}-{a.run}"
    sb = client()
    rows = setting(sb, "lab_held", []) or []
    rows = [r for r in rows if not (str(r.get("run_id")) == str(a.run) and r.get("channel") == a.channel)]
    rows.append({"run_id": str(a.run), "channel": a.channel, "title": d.get("title", ""), "artifact": name,
                 "style": a.style, "score": (res.get("judge") or {}).get("score"), "status": "held",
                 "at": datetime.now(timezone.utc).isoformat()})
    sb.table("settings").upsert({"key": "lab_held", "value": rows[-200:]}, on_conflict="key").execute()
    print(f"::notice::HELD for owner review: {a.channel} '{d.get('title', '')}' -> artifact {name}; "
          f"post with: gh workflow run publish-held.yml -f run_id={a.run} -f channel={a.channel}")
    return 0


def cmd_mark(a) -> int:
    sb = client()
    rows = setting(sb, "lab_held", []) or []
    hit = False
    for r in rows:
        if str(r.get("run_id")) == str(a.run) and r.get("channel") == a.channel:
            r["status"], r[f"{a.status}_at"], hit = a.status, datetime.now(timezone.utc).isoformat(), True
    if not hit:
        print(f"::warning::no lab_held entry for run {a.run} {a.channel}")
        return 0
    sb.table("settings").upsert({"key": "lab_held", "value": rows}, on_conflict="key").execute()
    print(f"lab_held: run {a.run} {a.channel} -> {a.status}")
    return 0


def cmd_status(a) -> int:
    rows = setting(client(), "lab_held", []) or []
    for r in rows:
        if str(r.get("run_id")) == str(a.run) and r.get("channel") == a.channel:
            print(r.get("status", ""))
            return 0
    print("missing")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("env")
    e.add_argument("--style", choices=sorted(ROUTES), required=True)
    e.add_argument("--free", action="store_true", help="free retry: free routes, normal posting")
    b = sub.add_parser("bundle")
    for k in ("--channel", "--style", "--rid", "--run", "--out"):
        b.add_argument(k, required=True)
    b.add_argument("--review", default="0")
    m = sub.add_parser("mark")
    m.add_argument("--run", required=True)
    m.add_argument("--channel", required=True)
    m.add_argument("--status", default="posted")
    s = sub.add_parser("status")
    s.add_argument("--run", required=True)
    s.add_argument("--channel", required=True)
    a = ap.parse_args()
    if a.cmd == "env":
        return cmd_env(a.style, a.free)
    if a.cmd == "bundle":
        return cmd_bundle(a)
    return cmd_mark(a) if a.cmd == "mark" else cmd_status(a)


if __name__ == "__main__":
    sys.exit(main())
