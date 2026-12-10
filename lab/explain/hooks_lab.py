"""lab/explain/hooks_lab.py: hook/script experiment for explain Shorts (words only, no render, no posting).

For each input JSON (title, narration list, facts list of {claim}):
  1. one LunaRoute call writes 5 alternative full narrations under the hook rules below;
  2. code drops candidates that break hard rules (word count, first-line length, 'Did you know', numbers
     that are not in the facts);
  3. a second LunaRoute call scores every candidate 0-10 for hook strength, clarity and fact-faithfulness
     and rejects any that uses a fact not in the list;
  4. the best 2 per video go to hooks.md (original vs best 2, scores, word counts) and hooks.json.

LunaRoute only (glm-5.3, thinking disabled). Never calls Anthropic. Keys come from the environment.

  python lab/explain/hooks_lab.py lab/explain/hooks_inputs/ev*.json --out out/hooks-sprint
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kit.llm import Client, StepFailed  # noqa: E402

STEPS = {"hooks_write": "lunaroute:glm-5.3", "hooks_score": "lunaroute:glm-5.3"}
CTA = "Follow for one space fact every day."
MIN_WORDS, MAX_WORDS, FIRST_MAX = 40, 55, 9
WPS = 2.9   # measured narration pace of the channel voice, words per second

WRITE_SCHEMA = {"type": "object", "required": ["candidates"], "properties": {"candidates": {
    "type": "array", "items": {"type": "object", "required": ["lines", "angle"], "properties": {
        "angle": {"type": "string"},
        "lines": {"type": "array", "items": {"type": "string", "minLength": 1}}}}}}}

SCORE_SCHEMA = {"type": "object", "required": ["scores"], "properties": {"scores": {
    "type": "array", "items": {"type": "object",
                               "required": ["n", "hook", "clarity", "faithful", "reject", "unsupported", "why"],
                               "properties": {"n": {"type": "number"}, "hook": {"type": "number"},
                                              "clarity": {"type": "number"}, "faithful": {"type": "number"},
                                              "reject": {"type": "boolean"},
                                              "unsupported": {"type": "array", "items": {"type": "string"}},
                                              "why": {"type": "string"}}}}}}


def words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9,.'\-]*", text))


NUMBER_WORDS = {w: str(i) for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty".split())}


def nums(text: str) -> set[str]:
    """Numbers in a text as digit strings; spelled-out zero-twenty count too ('ten times' in a fact allows '10')."""
    found = {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}
    return found | {NUMBER_WORDS[w] for w in re.findall(r"[a-z]+", text.lower()) if w in NUMBER_WORDS}


def rule_errors(lines: list[str], facts_text: str) -> list[str]:
    errs = []
    full = " ".join(lines)
    n = words(full)
    if not MIN_WORDS <= n <= MAX_WORDS:
        errs.append(f"{n} words (need {MIN_WORDS}-{MAX_WORDS})")
    if words(lines[0]) > FIRST_MAX:
        errs.append(f"first line has {words(lines[0])} words (max {FIRST_MAX})")
    if not re.search(r"[.?!]$", lines[-1]):
        errs.append("last line is not a complete sentence (ends without . ? !)")
    if re.search(r"\bdid you know\b", full, re.I):
        errs.append("uses 'Did you know'")
    extra = nums(full) - nums(facts_text)
    if extra:
        errs.append(f"numbers not in the facts: {sorted(extra)}")
    return errs


def write_prompt(d: dict, feedback: str = "") -> str:
    fl = "\n".join(f"- {f['claim']}" for f in d["facts"])
    orig = "\n".join(d["narration"])
    return (
        f"You write narration for a YouTube Short on the space channel Escape Velocity.\nTopic: {d['title']}\n\n"
        f"Checked facts (use ONLY these facts and numbers; never add a fact, date, name, number or cause that is not "
        f"here):\n{fl}\n\nCurrent narration (weak opening, too long):\n{orig}\n\n"
        "Write 5 DIFFERENT alternative full narrations, each from a different hook angle (e.g. surprising number, "
        "named person, contradiction, consequence, 'the one thing'). Rules for every candidate:\n"
        f"- lines: 4-7 spoken lines, plain spoken English, numbers as digits.\n"
        f"- Line 1 is the hook: fewer than 10 words, opens a curiosity gap or leads with a surprising number or name "
        "from the facts. Never 'Did you know', never a yes/no question, no throat-clearing ('In 1968...', 'Meet...').\n"
        f"- Total {MIN_WORDS}-{MAX_WORDS} words including everything (count them; about 15-18 seconds).\n"
        "- Hold the payoff (the answer the hook promises) until after about 60% of the words.\n"
        "- The LAST line must loop back into line 1 so a replay feels seamless: it is a COMPLETE sentence ending "
        "in . ? or ! that echoes line 1's key number, name or phrase, so hearing line 1 again right after it "
        "sounds like the natural next beat (e.g. last line 'That is how 3 men got 110 kilometres from the Moon.' -> "
        "line 1 '110 kilometres. That close.'). Never a dangling fragment, never a closing summary.\n"
        f"- A follow line ('{CTA}') only if it still fits inside {MAX_WORDS} words AND the loop still works; it "
        "may go just before the final loop line. Leave it out rather than break the budget.\n"
        "- Every sentence adds a fact or tension. No filler, no emoji, no em dashes.\n"
        "angle: 2-5 words naming the hook angle." + (f"\n\n{feedback}" if feedback else ""))


def score_prompt(d: dict, cands: list[dict]) -> str:
    fl = "\n".join(f"- {f['claim']}" for f in d["facts"])
    body = "\n\n".join(f"Candidate {i + 1}:\n" + "\n".join(c["lines"]) for i, c in enumerate(cands))
    return (
        f"You judge narrations for a YouTube Short about: {d['title']}\n\nThe ONLY allowed facts:\n{fl}\n\n{body}\n\n"
        "Score every candidate (n = its number) 0-10 on:\n"
        "- hook: would the first line alone stop a scroller in under 2 seconds (specific number/name, real "
        "curiosity gap, not vague, not clickbait)?\n"
        "- clarity: can a viewer follow it on one listen; is the payoff clear and landing after the middle; does "
        "the last line loop back into the first?\n"
        "- faithful: 10 = every claim is in the facts list exactly; lower for stretched wording.\n"
        "reject = true if ANY claim, number, date, name, cause or superlative is not supported by the facts list "
        "(list those phrases in unsupported). Be strict: 'the farthest' needs a fact saying so. A last line that is "
        "cut off or does not make sense on its own caps clarity at 4. why: one sentence.")


def run_video(cli: Client, d: dict) -> dict:
    facts_text = " ".join(f["claim"] for f in d["facts"])
    pool: list[dict] = []
    feedback = ""
    for rnd in range(3):
        try:
            out = cli.json_step("hooks_write", write_prompt(d, feedback), WRITE_SCHEMA, max_tokens=8000)
        except StepFailed as e:   # broken JSON from the gateway: the next round retries, the video does not die
            print(f"  round {rnd + 1} write failed: {e}", file=sys.stderr)
            if rnd == 2 and not pool:
                raise
            continue
        for c in out["candidates"]:
            lines = [ln.strip() for ln in c["lines"] if ln.strip()]
            if not lines:
                continue
            c = {"angle": c["angle"], "lines": lines, "words": words(" ".join(lines)), "round": rnd + 1}
            c["rule_errors"] = rule_errors(lines, facts_text)
            pool.append(c)
        ok = [c for c in pool if not c["rule_errors"]]
        if len(ok) >= 3:
            break
        feedback = ("Your previous candidates broke these rules: " + "; ".join(
            sorted({e for c in pool for e in c["rule_errors"]})) + ". Count the words of every line before replying; big numbers like 400,171 are one word but "
            "dates and times add up fast, so keep only 4-5 facts.")
    ok = [c for c in pool if not c["rule_errors"]]
    if ok:
        sc = cli.json_step("hooks_score", score_prompt(d, ok), SCORE_SCHEMA, max_tokens=3000)
        for s in sc["scores"]:
            i = int(s["n"]) - 1
            if 0 <= i < len(ok):
                ok[i]["score"] = {k: s[k] for k in ("hook", "clarity", "faithful", "reject", "unsupported", "why")}
    for c in ok:
        s = c.get("score")
        c["total"] = None if not s or s["reject"] else round(s["hook"] * 0.5 + s["clarity"] * 0.25 + s["faithful"] * 0.25, 2)
    # a broken payoff or loop (clarity < 6) never wins on hook strength alone
    ranked = sorted([c for c in ok if c["total"] is not None and c["score"]["clarity"] >= 6], key=lambda c: (-c["total"], -c["score"]["hook"]))
    orig = d["narration"]
    return {"id": d.get("id"), "title": d["title"],
            "original": {"lines": orig, "words": words(" ".join(orig)), "first_line_words": words(orig[0])},
            "best": ranked[:2], "candidates": pool}


def md(results: list[dict]) -> str:
    o = ["# Hooks sprint: original vs best 2 (LunaRoute glm-5.3)", "",
         f"Rules: first line < 10 words, {MIN_WORDS}-{MAX_WORDS} words, payoff after ~60%, last line loops to the first, "
         "facts only. Total = 0.5 hook + 0.25 clarity + 0.25 faithful. Seconds at "
         f"{WPS} words/s.", ""]
    for r in results:
        og = r["original"]
        o += [f"## {r['title']}", "", f"**Original** ({og['words']} words, ~{og['words'] / WPS:.0f} s; first line "
              f"{og['first_line_words']} words)", ""] + [f"> {ln}" for ln in og["lines"]] + [""]
        if not r["best"]:
            o += ["_No candidate passed the rules and the fact check._", ""]
        for k, c in enumerate(r["best"], 1):
            s = c["score"]
            o += [f"**Best {k}: {c['angle']}** ({c['words']} words, ~{c['words'] / WPS:.0f} s) total {c['total']} "
                  f"(hook {s['hook']}, clarity {s['clarity']}, faithful {s['faithful']})", ""]
            o += [f"> {ln}" for ln in c["lines"]] + ["", f"_Judge: {s['why']}_", ""]
        dropped = [c for c in r["candidates"] if c["rule_errors"] or (c.get("score") or {}).get("reject")]
        if dropped:
            o += ["<details><summary>Dropped candidates</summary>", ""]
            for c in dropped:
                why = "; ".join(c["rule_errors"]) or "judge rejected: " + ", ".join(c["score"]["unsupported"]) or c["score"]["why"]
                o.append(f"- ({c['words']} w) {c['lines'][0]} -- {why}")
            o += ["", "</details>", ""]
    return "\n".join(o)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--out", default="out/hooks-sprint")
    a = ap.parse_args()
    out = Path(a.out)
    cli = Client(out, max_usd=0.0)
    for step, spec in STEPS.items():
        assert spec.startswith("lunaroute:"), "hooks lab is LunaRoute only"
        cli.cfg["steps"][step] = spec
        cli.cfg.setdefault("thinking_disabled", []).append(step)
    results, failed = [], 0
    for p in a.inputs:
        d = json.loads(Path(p).read_text())
        try:
            r = run_video(cli, d)
        except StepFailed as e:
            failed += 1
            print(f"{p}: FAILED {e}", file=sys.stderr)
            r = {"id": d.get("id"), "title": d["title"], "error": str(e),
                 "original": {"lines": d["narration"], "words": words(" ".join(d["narration"])),
                              "first_line_words": words(d["narration"][0])}, "best": [], "candidates": []}
        results.append(r)
        print(f"{p}: {len(r['best'])} best of {len(r['candidates'])} candidates")
    (out / "hooks.json").write_text(json.dumps(results, indent=1, ensure_ascii=False))
    (out / "hooks.md").write_text(md(results))
    print((out / "hooks.md").read_text())
    return 1 if failed == len(results) else 0


if __name__ == "__main__":
    sys.exit(main())
