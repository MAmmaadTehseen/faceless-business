"""lab/gates/tt_judge.py <tt_testset.json> <out dir>: one focused translation check per item on LunaRoute text models.

Every item is asked alone: is <native> the correct everyday translation of <English word> in <language>? 3 repeats per
model. LunaRoute only (zero marginal cost), thinking off. Results are saved after every 50 calls (results.json).
"""
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB / "kit"))
from llm import Client  # noqa: E402

CANDIDATES = ["glm-5.3", "glm-5.3-flash", "deepseek-4.1-flash", "muse-spark-open", "clairic-flash", "clef-flash", "djev",
              "pplx-decider-v1.3"]
REPEATS = int(os.environ.get("REPEATS", "3"))
WORKERS = int(os.environ.get("WORKERS", "6"))
SCHEMA = {"type": "object", "required": ["correct", "reason"], "properties": {
    "correct": {"type": "boolean"}, "reason": {"type": "string"}}}


def prompt(it):
    return (f"Is \"{it['native']}\" the correct everyday translation of the English word \"{it['word']}\" (the common "
            f"everyday noun) in {it['language']}?\n"
            f"Answer correct=false if it is a different word, a related word with a different meaning, misspelled, written in "
            f"a script that is not the standard script for {it['language']}, a word from another language, or has the wrong "
            "grammatical gender or article. An article is optional; if one is given it must be the right one. "
            "Answer correct=true only if a native speaker would accept it as the normal word. reason: at most 15 words.")


class Lr(Client):
    def __init__(self, out, model):
        super().__init__(out, max_usd=0.0001, timeout=120)
        self._m = model
        self.cfg["thinking_disabled"] = list(self.cfg.get("thinking_disabled", [])) + ["translate"]

    def route(self, step):
        return "lunaroute", self._m

    def _save(self):   # in-memory log only (threads share nothing on disk)
        pass


MAX_TOKENS = int(os.environ.get("MAX_TOKENS", "1500"))
RETRIES = int(os.environ.get("RETRIES", "0"))   # an error is retried this many times before it counts as "wrong"


def ask(model, it):
    t0 = time.time()
    errs = []
    for _ in range(1 + RETRIES):
        cli = Lr(OUT / "calls", model)
        try:
            r = cli.json_step("translate", prompt(it), SCHEMA, max_tokens=MAX_TOKENS)
            return {"correct": bool(r["correct"]), "reason": str(r.get("reason", ""))[:200], "s": round(time.time() - t0, 1),
                    "retried": len(errs), "first_errors": errs}
        except Exception as e:
            errs.append(f"{type(e).__name__}: {str(e)[:160]}")
    return {"error": errs[-1], "first_errors": errs[:-1], "retried": len(errs) - 1, "s": round(time.time() - t0, 1)}


def main():
    global OUT
    ts = json.loads(Path(sys.argv[1]).read_text())
    OUT = Path(sys.argv[2])
    OUT.mkdir(parents=True, exist_ok=True)
    items = ts["items"]
    # probe: a model must answer 8 of 10 mixed items without error to be included
    probe = items[:5] + [x for x in items if not x["correct"]][:5]
    models, probe_log = [], {}
    fixed = [m for m in os.environ.get("MODELS", "").split(",") if m]
    for m in ([] if fixed else CANDIDATES):
        with ThreadPoolExecutor(5) as ex:
            res = list(ex.map(lambda it: ask(m, it), probe))
        ok = sum("error" not in r for r in res)
        probe_log[m] = {"ok": ok, "errors": [r["error"] for r in res if "error" in r][:3]}
        print("probe", m, ok, "/ 10", probe_log[m]["errors"][:1], flush=True)
        if ok >= 8:
            models.append(m)
    models = fixed or models
    results, lock = [], threading.Lock()
    prev = Path(os.environ["RESUME"]) if os.environ.get("RESUME") else None
    if prev and prev.exists():   # a previous window's partial results: keep them, skip their tasks
        results = [r for r in json.loads(prev.read_text())["results"] if r["model"] in models]
    done = {(r["model"], r["rep"], r["id"]) for r in results}
    tasks = [(m, rep, it) for rep in range(REPEATS) for it in items for m in models if (m, rep, it["id"]) not in done]
    deadline = os.environ.get("DEADLINE_UTC", "")   # HH:MM UTC: start no new call after it (production slots)
    print(f"{len(done)} results resumed, {len(tasks)} tasks to run, deadline {deadline or 'none'}", flush=True)

    def save():
        (OUT / "results.json").write_text(json.dumps({"models": models, "probe": probe_log, "repeats": REPEATS,
                                                      "max_tokens": MAX_TOKENS, "retries": RETRIES,
                                                      "complete": len({(r["model"], r["rep"], r["id"]) for r in results})
                                                      == REPEATS * len(items) * len(models),
                                                      "results": results}, ensure_ascii=False))

    def do(t):
        m, rep, it = t
        if deadline and time.strftime("%H:%M", time.gmtime()) >= deadline:
            return None
        r = ask(m, it)
        r.update({"model": m, "rep": rep, "id": it["id"]})
        with lock:
            results.append(r)
            if len(results) % 50 == 0:
                save()
                print(len(results), "/", len(tasks), flush=True)
        return r

    t0 = time.time()
    with ThreadPoolExecutor(WORKERS) as ex:
        list(ex.map(do, tasks))
    save()
    print(f"done {len(results)} calls in {time.time() - t0:.0f}s; models {models}", flush=True)


if __name__ == "__main__":
    main()
