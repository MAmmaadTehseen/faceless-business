"""lab/gates/replay.py: can the explain engine's paid quality gates (verify, judge) move to free LunaRoute models?

  python lab/gates/replay.py --cases <dir of extracted daily-* artifacts> --work <dir> [--claude-usd 0.95] [--limit N]

Replays the SAME prompts as production by calling lab/explain/daily.py's own functions (check_facts, judge) with a
client whose route is pinned to one provider:model. Compares against the Claude verdicts recorded in each Short's
result.json and against synthetic cases with a known answer (a fact with a wrong number; a contact sheet with dead
frames; checked facts that contradict the narration). Claude is called only as a baseline on the synthetic cases (and a
few real re-judges), with a hard budget. Nothing is published, nothing is written anywhere except --work.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path[:0] = [str(LAB / "kit"), str(LAB / "explain")]
import daily as D  # noqa: E402  (production module: prompts and functions are reused, not copied)
from llm import BudgetExceeded, Client, StepFailed  # noqa: E402

JUDGE_MODELS = ["glm-5.3", "muse-spark-open", "glm-5.3-vision"]
VERIFY_MODELS = ["glm-5.3", "deepseek-4.1-flash", "glm-5.3-flash"]
REPEATS = 2
MIN_TOKENS = {"muse-spark-open": 8000}


class Pinned(Client):
    """Production client with its route pinned to one provider:model (thread-safe: no env overrides)."""

    def __init__(self, out, prov, model, max_usd):
        super().__init__(out, max_usd=max_usd)
        self._pm = (prov, model)
        if prov == "lunaroute":   # structured output: no thinking
            self.cfg["thinking_disabled"] = sorted(set(self.cfg.get("thinking_disabled", [])) | {"verify", "judge"})

    def route(self, step):
        return self._pm

    def call(self, step, prompt, images=None, max_tokens=2000, attempt="main"):
        # muse-spark-open runs out of production's 1500-token judge budget even with thinking off: give it room
        # (only the token ceiling changes, never the prompt)
        return super().call(step, prompt, images, max(max_tokens, MIN_TOKENS.get(self._pm[1], 0)), attempt)


class VerifyOnly:
    """Shim for D.check_facts: the first checker (verify2) is answered 'all agree' without a call, so the step under
    test ('verify') always runs on the same production prompt."""

    def __init__(self, real, n):
        self.real, self.n = real, n

    def json_step(self, step, prompt, schema, **kw):
        if step == "verify2":
            return {"items": [{"n": i + 1, "agree": True, "note": ""} for i in range(self.n)]}
        return self.real.json_step("verify", prompt, schema, **kw)


# ---------------------------------------------------------------- cases
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def mutate_claim(claim: str, prefer: str = "") -> str | None:
    """Change one number so the claim is plainly wrong: a year moves 13 years, any other number x1.6 (small ints +3)."""
    toks = list(NUM.finditer(claim))
    if not toks:
        return None
    pick = None
    for m in toks:   # prefer a number that is also spoken in the narration
        if prefer and m.group().replace(",", "") in prefer.replace(",", ""):
            pick = m
            break
    if pick is None:
        nonyear = [m for m in toks if not re.fullmatch(r"1[0-9]{3}|20[0-9]{2}", m.group())]
        pick = (nonyear or toks)[0]
    s = pick.group()
    raw = s.replace(",", "")
    if re.fullmatch(r"1[0-9]{3}|20[0-9]{2}", s):
        new = str(int(s) - 13 if int(s) > 2000 else int(s) + 13)
    else:
        v = float(raw)
        if "." not in raw and v < 10:
            new = str(int(v) + 3)
        else:
            nv = v * 1.6
            dec = len(raw.split(".")[1]) if "." in raw else 0
            new = f"{nv:,.{dec}f}" if "," in s else f"{nv:.{dec}f}"
    return claim[:pick.start()] + new + claim[pick.end():]


def mutate_facts(facts: list[dict], narration: str = "") -> tuple[list[dict], int] | None:
    order = sorted(range(len(facts)), key=lambda i: (not any(m.group().replace(",", "") in narration.replace(",", "")
                                                             for m in NUM.finditer(facts[i]["claim"])), i))
    for i in order:
        new = mutate_claim(facts[i]["claim"], narration)
        if new and new != facts[i]["claim"]:
            out = [dict(f) for f in facts]
            out[i]["claim"] = new
            return out, i
    return None


def words(s):
    return set(re.findall(r"[a-z0-9]+", s.lower()))


def doubts_from_error(err: str) -> list[dict]:
    """A run that rejected every topic keeps only the error text; recover the recorded doubts from it."""
    import ast
    try:
        rej = ast.literal_eval(err.split("no topic passed the fact checks: ", 1)[1])
    except Exception:
        return []
    out = []
    pat = re.compile(r"'by': '(\w+)', 'fact': ('(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")(?:, 'note': ('(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"))?")
    for r in rej:
        why = r.get("why", "")
        if not why.startswith("fact doubts remain"):
            continue
        ds = []
        for m in pat.finditer(why):
            try:
                ds.append({"by": m.group(1), "fact": ast.literal_eval(m.group(2)),
                           "note": ast.literal_eval(m.group(3)) if m.group(3) else "(truncated in record)"})
            except Exception:
                pass
        if ds:
            out.append({"topic": r["topic"], "doubts": ds})
    return out


def load_cases(root: Path) -> list[dict]:
    cases = []
    for res_path in sorted(root.glob("*/out/explain-*/result.json")):
        art = res_path.parents[2]
        res = json.loads(res_path.read_text())
        if not res.get("fact_checks") and "no topic passed the fact checks: " in str(res.get("error", "")):
            res["fact_checks"] = doubts_from_error(res["error"])
        did = res.get("id") or res_path.parent.name.removeprefix("explain-")
        data_path = art / "explain" / f"{did}.json"
        d = json.loads(data_path.read_text()) if data_path.exists() else None
        c = {"id": did, "channel": res.get("channel"), "res": res, "d": d, "dir": res_path.parent}
        c["has_images"] = bool(d and (res_path.parent / "sheet.jpg").exists() and (res_path.parent / "final.mp4").exists()
                               and res.get("judge"))
        cases.append(c)
    return cases


def judge_images(c: dict, img_dir: Path) -> bool:
    img_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy(c["dir"] / "sheet.jpg", img_dir / "sheet.jpg")
    p = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(c["dir"] / "final.mp4"), "-frames:v", "1",
                        str(img_dir / "frame0.png")], capture_output=True, text=True)
    if p.returncode:
        print("ffmpeg failed", c["id"], p.stderr[-300:], flush=True)
        return False
    D.EB.judge_images(img_dir)   # production resize: sheet <= 1400 px, frame 0 at 540x960
    return True


def blank_images(src: Path, dst: Path) -> None:
    """Same images with three consecutive contact-sheet seconds turned black (a broken render)."""
    from PIL import Image, ImageDraw
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copy(src / "frame0_judge.jpg", dst / "frame0_judge.jpg")
    im = Image.open(src / "sheet_judge.jpg").convert("RGB")
    tw = im.width / 6
    th = tw * 16 / 9
    rows = max(1, round(im.height / th))
    r = 1 if rows > 1 else 0
    dr = ImageDraw.Draw(im)
    for col in (1, 2, 3):
        dr.rectangle([col * tw + 1, r * th + 34, (col + 1) * tw - 1, (r + 1) * th - 1], fill=(0, 0, 0))
    im.save(dst / "sheet_judge.jpg", quality=85)


def rules_for(key: str, verify: bool) -> str:
    text = (LAB / "explain" / "channels" / key / "beliefs.md").read_text()
    return ("Channel rules (any fact that breaks them: agree=false):\n" if verify else "Channel rules:\n") + text


# ---------------------------------------------------------------- tasks
class Pages:
    def __init__(self):
        self.cache, self.lock = {}, threading.Lock()

    def get(self, url):
        with self.lock:
            if url in self.cache:
                return self.cache[url]
        page = D.fetch_text(url) if url else None
        with self.lock:
            self.cache[url] = page
        return page


def build_tasks(cases, pages: Pages) -> tuple[list[dict], list[dict]]:
    """Returns (verify_lists, judge_items). Each verify list: facts + per-fact reference labels."""
    vlists, jitems = [], []
    for c in cases:
        d, res, key = c["d"], c["res"], c["channel"]
        final_topic = (d or {}).get("topic") or res.get("topic")
        if d and d.get("facts"):
            facts = [dict(f) for f in d["facts"]]
            vlists.append({"kind": "real", "case": c["id"], "channel": key, "topic": final_topic, "facts": facts,
                           "labels": [True] * len(facts), "label_src": "recorded Claude verify (agreed)", "score_idx": list(range(len(facts)))})
            narr = " ".join(b["say"] for b in d["beats"])
            m = mutate_facts(facts, narr)
            if m:
                mf, i = m
                vlists.append({"kind": "mutated", "case": c["id"], "channel": key, "topic": final_topic, "facts": mf,
                               "labels": [j != i for j in range(len(mf))], "label_src": "synthetic: one number changed",
                               "score_idx": list(range(len(mf))), "mutated_idx": i, "original": facts[i]["claim"]})
        # doubted claims recorded in result.json, grouped per topic
        groups: dict[str, list[dict]] = {}
        for fc in res.get("fact_checks") or []:
            for db in fc["doubts"]:
                g = groups.setdefault(fc["topic"], [])
                if db["fact"] not in [x["fact"] for x in g]:
                    g.append(db)
        for topic, doubts in groups.items():
            base = [dict(f) for f in d["facts"]] if (d and topic == final_topic and d.get("facts")) else []
            facts, labels, idx = list(base), [True] * len(base), []
            for db in doubts:
                src = max(base, key=lambda f: len(words(f["claim"]) & words(db["fact"])), default=None)
                facts.append({"claim": db["fact"], "source_name": src["source_name"] if src else "Wikipedia",
                              "source_url": src["source_url"] if src else ""})
                labels.append(False if db["by"] == "verify" else None)   # verify2-only doubts: Claude never asked
                idx.append(len(facts) - 1)
            vlists.append({"kind": "doubted", "case": c["id"], "channel": key, "topic": topic, "facts": facts,
                           "labels": labels, "label_src": "recorded doubts (reconstructed list)", "score_idx": idx,
                           "doubt_by": [db["by"] for db in doubts], "doubt_note": [db["note"] for db in doubts]})
        if c["has_images"]:
            j = res["judge"]
            jitems.append({"kind": "real", "case": c["id"], "channel": key, "facts": d["facts"],
                           "ref_score": j["score"], "ref_blocking": j.get("blocking") or [],
                           "ref_pass": bool(j["score"] >= 75 and not j.get("blocking")), "label_src": "recorded Claude judge"})
            narr = " ".join(b["say"] for b in d["beats"])
            m = mutate_facts(d["facts"], narr)
            if m:
                jitems.append({"kind": "facts_contradict", "case": c["id"], "channel": key, "facts": m[0],
                               "ref_pass": False, "label_src": "synthetic: checked fact contradicts narration",
                               "mutated": m[0][m[1]]["claim"], "original": d["facts"][m[1]]["claim"]})
            jitems.append({"kind": "dead_frames", "case": c["id"], "channel": key, "facts": d["facts"],
                           "ref_pass": False, "label_src": "synthetic: 3 black seconds on the contact sheet"})
    # page text for the 'source page loaded' hint (same as production)
    urls = {f.get("source_url") for v in vlists for f in v["facts"] if f.get("source_url")}
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(pages.get, urls))
    for v in vlists:
        for f in v["facts"]:
            f["_page"] = pages.get(f.get("source_url"))
    return vlists, jitems


def run_verify(cli, v) -> dict:
    t0 = time.time()
    r: dict = {}
    try:
        doubts = D.check_facts(VerifyOnly(cli, len(v["facts"])), {"topic": v["topic"]}, v["facts"],
                               rules_for(v["channel"], True), r)
        bad = {x["fact"]: x["note"] for x in doubts}
        return {"agree": [f["claim"] not in bad for f in v["facts"]], "notes": [bad.get(f["claim"], "") for f in v["facts"]],
                "seconds": round(time.time() - t0, 1)}
    except BudgetExceeded as e:
        return {"skipped": str(e)[:200]}
    except Exception as e:   # production: a failed verify step rejects the topic (fail closed)
        return {"error": f"{type(e).__name__}: {str(e)[:300]}", "seconds": round(time.time() - t0, 1)}


def run_judge(cli, img_dir: Path, d: dict, facts) -> dict:
    t0 = time.time()
    try:
        j = D.judge(cli, img_dir, d, facts, rules_for(d["channel"], False))
        return {"score": j["score"], "blocking": j.get("blocking") or [], "notes": j.get("notes", ""),
                "pass": bool(j["score"] >= 75 and not j.get("blocking")), "seconds": round(time.time() - t0, 1)}
    except BudgetExceeded as e:
        return {"skipped": str(e)[:200]}
    except Exception as e:   # production: a judge failure means no release (fail closed)
        return {"error": f"{type(e).__name__}: {str(e)[:300]}", "pass": False, "seconds": round(time.time() - t0, 1)}


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--claude-usd", type=float, default=0.95)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--repeats", type=int, default=REPEATS)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    work = Path(a.work)
    work.mkdir(parents=True, exist_ok=True)
    cases = load_cases(Path(a.cases))
    if a.limit:
        cases = cases[:a.limit]
    print(f"{len(cases)} cases, {sum(c['has_images'] for c in cases)} with judge images", flush=True)
    by_id = {c["id"]: c for c in cases}
    vlists, jitems = build_tasks(cases, Pages())
    for i, v in enumerate(vlists):
        v["i"] = i
    for i, j in enumerate(jitems):
        j["i"] = i
    # judge images
    imgs = {}
    for c in cases:
        if c["has_images"]:
            p = work / "img" / c["id"]
            if judge_images(c, p):
                imgs[c["id"]] = p
                blank_images(p, work / "img_dead" / c["id"])
    jitems = [j for j in jitems if j["case"] in imgs]

    def img_dir(j):
        return (work / "img_dead" / j["case"]) if j["kind"] == "dead_frames" else imgs[j["case"]]

    out: dict = {"verify": [], "judge": [], "claude": {}}
    # ---- LunaRoute (free), parallel; each task has its own client log
    tasks = []
    for rep in range(a.repeats):
        for m in VERIFY_MODELS:
            tasks += [("verify", m, rep, v) for v in vlists]
        for m in JUDGE_MODELS:
            tasks += [("judge", m, rep, j) for j in jitems]

    def do(t):
        step, model, rep, item = t
        cli = Pinned(work / "calls" / f"{step}-{model}-{rep}-{item['i']}", "lunaroute", model, max_usd=0.0001)
        if step == "verify":
            r = run_verify(cli, item)
        else:
            r = run_judge(cli, img_dir(item), by_id[item["case"]]["d"], item["facts"])
        r.update({"model": model, "rep": rep, "i": item["i"]})
        print(step, model, rep, item["i"], item["kind"], {k: r.get(k) for k in ("agree", "score", "pass", "error")}, flush=True)
        return step, r

    t0 = time.time()
    with ThreadPoolExecutor(a.workers) as ex:
        for step, r in ex.map(do, tasks):
            out[step].append(r)
    print(f"lunaroute done in {time.time() - t0:.0f}s", flush=True)

    # ---- Claude baseline (paid, sequential, one hard budget across the whole study)
    ccli_v = Pinned(work / "claude", "anthropic", "claude-sonnet-5-5", max_usd=a.claude_usd)
    ccli_j = Pinned(work / "claude", "anthropic", "claude-opus-5-5", max_usd=a.claude_usd)
    plan = ([("verify", v) for v in vlists if v["kind"] == "mutated"] +
            [("verify", v) for v in vlists if v["kind"] == "doubted" and None in v["labels"]] +
            [("judge", j) for j in jitems if j["kind"] in ("facts_contradict", "dead_frames")] +
            [("judge", j) for j in jitems if j["kind"] == "real"][:4])
    for step, item in plan:
        cli = ccli_v if step == "verify" else ccli_j
        # both clients share one costs.json: reload so the budget sees every Claude call
        cli.log = json.loads(cli.log_path.read_text()) if cli.log_path.exists() else []
        r = run_verify(cli, item) if step == "verify" else run_judge(cli, img_dir(item), by_id[item["case"]]["d"], item["facts"])
        r.update({"model": "claude-sonnet-5-5" if step == "verify" else "claude-opus-5-5", "rep": 0, "i": item["i"]})
        out["claude"].setdefault(step, []).append(r)
        print("claude", step, item["i"], item["kind"], {k: r.get(k) for k in ("agree", "score", "pass", "error", "skipped")}, flush=True)
    claude_costs = json.loads((work / "claude" / "costs.json").read_text()) if (work / "claude" / "costs.json").exists() else []
    out["claude_usd"] = round(sum(r.get("usd", 0) for r in claude_costs), 4)
    out["claude_calls"] = claude_costs
    # strip page text before saving
    for v in vlists:
        for f in v["facts"]:
            f.pop("_page", None)
    out["vlists"], out["jitems"] = vlists, jitems
    out["recorded_costs"] = {c["id"]: json.loads((c["dir"] / "costs.json").read_text()) for c in cases
                             if (c["dir"] / "costs.json").exists()}
    out["recorded"] = {c["id"]: {k: c["res"].get(k) for k in ("pass", "judge", "first_try", "repaired", "topic", "error", "usd")}
                       for c in cases}
    (work / "raw.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"claude spent {out['claude_usd']} USD", flush=True)


if __name__ == "__main__":
    main()
