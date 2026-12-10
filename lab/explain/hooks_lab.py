"""lab/explain/hooks_lab.py: hook/script experiment for explain Shorts (words only, no render, no posting).

For each input JSON (title, narration list, facts list of {claim}, optional channel):
  1. one LunaRoute call writes 5 alternative full narrations under the hook + writing rules below;
  2. code checks every candidate: hard rules (word count, complete last line) plus the deterministic
     writing checker lab/explain/writing_rules.py (AI-writing tells, audio-only references, reading grade,
     sentence length, first line < 10 words, loop to the first line, numbers only from the facts);
  3. candidates with violations go back ONCE, each with its own violation list, for a rewrite;
  4. a second LunaRoute call scores the clean candidates 0-10 for hook, clarity, fact-faithfulness and
     sound (works with sound off AND sound only), flags the viral-hooks four killers, rejects unsupported facts;
  5. the best 2 per video go to <name>.md (original vs best 2, word counts, grade, violations found/fixed).

LunaRoute only (glm-5.3, thinking disabled). Never calls Anthropic. Keys come from the environment.

  python lab/explain/hooks_lab.py lab/broll/inputs/bee.json ... --out out/writing-sprint --name writing
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit.llm import Client, StepFailed  # noqa: E402
import writing_rules as wr  # noqa: E402

STEPS = {"hooks_write": "lunaroute:glm-5.3", "hooks_rewrite": "lunaroute:glm-5.3", "hooks_score": "lunaroute:glm-5.3"}
MIN_WORDS, MAX_WORDS = 40, 55
WPS = 2.9   # measured narration pace of the channel voice, words per second
KILLERS = ["late topic", "confusing", "not aimed at viewer", "no open question"]

CHANNELS = {  # key -> (display name, subject, follow line)
    "escapevelocity": ("Escape Velocity", "space", "Follow for one space fact every day."),
    "hiddenpowers": ("Hidden Powers", "animal and nature abilities", "Follow for one hidden power every day."),
    "howitworksdrawn": ("How It Works Drawn", "how everyday things work", "Follow for one everyday thing explained every day."),
    "whereitallbegan": ("Where It All Began", "true origin stories", "Follow for one true origin story every day."),
}

CAND = {"type": "object", "required": ["lines", "angle"], "properties": {
    "angle": {"type": "string"}, "lines": {"type": "array", "items": {"type": "string", "minLength": 1}}}}
WRITE_SCHEMA = {"type": "object", "required": ["candidates"], "properties": {"candidates": {"type": "array", "items": CAND}}}
REWRITE_SCHEMA = {"type": "object", "required": ["rewrites"], "properties": {"rewrites": {"type": "array", "items": {
    "type": "object", "required": ["n", "lines"], "properties": {
        "n": {"type": "number"}, "lines": {"type": "array", "items": {"type": "string", "minLength": 1}}}}}}}
SCORE_SCHEMA = {"type": "object", "required": ["scores"], "properties": {"scores": {
    "type": "array", "items": {"type": "object",
                               "required": ["n", "hook", "clarity", "faithful", "sound", "killers", "reject", "unsupported", "why"],
                               "properties": {"n": {"type": "number"}, "hook": {"type": "number"},
                                              "clarity": {"type": "number"}, "faithful": {"type": "number"},
                                              "sound": {"type": "number"},
                                              "killers": {"type": "array", "items": {"type": "string"}},
                                              "reject": {"type": "boolean"},
                                              "unsupported": {"type": "array", "items": {"type": "string"}},
                                              "why": {"type": "string"}}}}}}

words = wr.words


def channel(d: dict) -> tuple[str, str, str]:
    return CHANNELS.get(d.get("channel") or "escapevelocity", CHANNELS["escapevelocity"])


def hard_errors(lines: list[str]) -> list[str]:
    errs = []
    n = words(" ".join(lines))
    if not MIN_WORDS <= n <= MAX_WORDS:
        errs.append(f"{n} words (need {MIN_WORDS}-{MAX_WORDS})")
    if not re.search(r"[.?!]$", lines[-1]):
        errs.append("last line is not a complete sentence (ends without . ? !)")
    return errs


def all_problems(lines: list[str], facts_text: str) -> list[dict]:
    return [{"rule": "length" if "words" in e else "incomplete-end", "detail": e, "line": 0}
            for e in hard_errors(lines)] + wr.check(lines, facts_text)


WRITING_RULES = (
    "Writing rules (a code checker enforces every one; break one and the candidate is sent back):\n"
    "- Plain spoken English at about a 6th-8th grade reading level. Common short words (use, not utilize).\n"
    "- Every sentence 16 words or fewer, one idea per sentence. Vary the length.\n"
    "- Speak to the viewer: 'you/your' where it fits; the topic must be clear in the first 3 words.\n"
    "- Line 1 opens a real question or an A-vs-B contrast (what people assume vs what the facts show).\n"
    "- Must work with SOUND ONLY: never point at pictures ('as you can see', 'look at this', 'this chart', "
    "'on screen'). Must work with SOUND OFF: every line reads clearly as a caption on its own.\n"
    "- Banned AI tells: 'not X but Y' / 'it's not just' / 'isn't about'; 'Here's the thing'; 'Let that sink in'; "
    "'Nobody tells you'; 'Did you know'; 'Imagine...'; 'In today's world'; dramatic fragment pairs like "
    "'One tiny dancer, one living map.'; words like delve, testament, tapestry, pivotal, crucial, landscape, "
    "showcase, robust, moreover; inflated significance ('stands as', 'legacy'); lists of three when the facts "
    "do not give exactly three; any dash (use a period or comma).\n"
    "- Numbers: only numbers that appear in the facts (spelled numbers like 'one' count as numbers too, so "
    "avoid 'one' as a word unless the facts say one).\n")


def write_prompt(d: dict, feedback: str = "") -> str:
    name, subject, cta = channel(d)
    fl = "\n".join(f"- {f['claim']}" for f in d["facts"])
    orig = "\n".join(d["narration"])
    return (
        f"You write narration for a YouTube Short on the channel {name} ({subject}).\nTopic: {d['title']}\n\n"
        f"Checked facts (use ONLY these facts and numbers; never add a fact, date, name, number or cause that is not "
        f"here):\n{fl}\n\nCurrent narration (weak opening, too long):\n{orig}\n\n"
        "Write 5 DIFFERENT alternative full narrations, each from a different hook angle (e.g. surprising number, "
        "named person, contradiction, consequence, 'the one thing'). Rules for every candidate:\n"
        "- lines: 4-7 spoken lines, numbers as digits.\n"
        "- Line 1 is the hook: fewer than 10 words, opens a curiosity gap or leads with a surprising number or name "
        "from the facts. Never a yes/no question, no throat-clearing ('In 1968...', 'Meet...').\n"
        f"- Total {MIN_WORDS}-{MAX_WORDS} words including everything (count them; about 15-18 seconds).\n"
        "- Hold the payoff (the answer the hook promises) until after about 60% of the words.\n"
        "- The LAST line must loop back into line 1 so a replay feels seamless: a COMPLETE sentence ending in . ? "
        "or ! that repeats line 1's key number, name or phrase word for word, so hearing line 1 again right after "
        "it sounds like the natural next beat. Never a dangling fragment, never a closing summary.\n"
        f"- A follow line ('{cta}') only if it still fits inside {MAX_WORDS} words AND the loop still works; it "
        "may go just before the final loop line. Leave it out rather than break the budget.\n"
        "- Every sentence adds a fact or tension. No filler, no emoji.\n"
        + WRITING_RULES + "angle: 2-5 words naming the hook angle." + (f"\n\n{feedback}" if feedback else ""))


def rewrite_prompt(d: dict, bad: list[dict]) -> str:
    fl = "\n".join(f"- {f['claim']}" for f in d["facts"])
    body = "\n\n".join(
        f"Narration {i + 1}:\n" + "\n".join(c["lines"]) + "\nProblems found by the checker:\n" +
        "\n".join(f"- line {p['line'] or 'all'}: {p['rule']}: {p['detail']}" for p in c["first_problems"])
        for i, c in enumerate(bad))
    return (
        f"These Short narrations about '{d['title']}' broke writing rules. Rewrite each one (n = its number) so "
        "every listed problem is gone, keeping its hook angle, its facts and its loop (the last line repeats line "
        f"1's key number or phrase). Keep {MIN_WORDS}-{MAX_WORDS} words in 4-7 lines, line 1 under 10 words, every "
        "sentence 16 words or fewer, and the last line a complete sentence.\n\n"
        f"The ONLY allowed facts:\n{fl}\n\n" + WRITING_RULES + "\n" + body)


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
        "- sound: does it work with SOUND OFF (each line reads as a caption on its own) AND with SOUND ONLY (no "
        "line needs a picture to make sense; nothing like 'look at this' or 'as you can see')?\n"
        "killers: list which of the four hook killers the opening has, using exactly these labels: "
        "'late topic' (the subject is not named in the first 3 words), 'confusing' (needs a second read), "
        "'not aimed at viewer' (no 'you' or felt stake for the viewer), 'no open question' (no question left "
        "open and no A-vs-B contrast between what people assume and what is true). Empty list if none.\n"
        "reject = true if ANY claim, number, date, name, cause or superlative is not supported by the facts list "
        "(list those phrases in unsupported). Be strict: 'the farthest' needs a fact saying so. A last line that is "
        "cut off or does not make sense on its own caps clarity at 4. why: one sentence.")


def _clean(c: dict) -> list[str]:
    return [ln.strip() for ln in c.get("lines", []) if isinstance(ln, str) and ln.strip()]


def run_video(cli: Client, d: dict) -> dict:
    facts_text = " ".join(f["claim"] for f in d["facts"])
    pool: list[dict] = []
    feedback = ""
    for rnd in range(2):
        try:
            out = cli.json_step("hooks_write", write_prompt(d, feedback), WRITE_SCHEMA, max_tokens=8000)
        except StepFailed as e:   # broken JSON from the gateway: the next round retries, the video does not die
            print(f"  round {rnd + 1} write failed: {e}", file=sys.stderr)
            if rnd == 1 and not pool:
                raise
            continue
        fresh = []
        for c in out["candidates"]:
            lines = _clean(c)
            if not lines:
                continue
            c = {"angle": c["angle"], "round": rnd + 1, "first_lines": lines, "lines": lines}
            c["first_problems"] = all_problems(lines, facts_text)
            c["problems"] = c["first_problems"]
            fresh.append(c)
        bad = [c for c in fresh if c["first_problems"]]
        if bad:   # one rewrite round, each candidate with its own violation list
            try:
                rw = cli.json_step("hooks_rewrite", rewrite_prompt(d, bad), REWRITE_SCHEMA, max_tokens=8000)
                for r in rw["rewrites"]:
                    i = int(r["n"]) - 1
                    lines = _clean(r)
                    if 0 <= i < len(bad) and lines:
                        bad[i]["lines"] = lines
                        bad[i]["rewritten"] = True
                        bad[i]["problems"] = all_problems(lines, facts_text)
            except StepFailed as e:
                print(f"  round {rnd + 1} rewrite failed: {e}", file=sys.stderr)
        pool += fresh
        if sum(1 for c in pool if not c["problems"]) >= 3:
            break
        feedback = ("Previous candidates still broke: " + "; ".join(sorted({p["rule"] for c in pool for p in c["problems"]})) +
                    ". Count the words of every line and sentence before replying.")
    for c in pool:
        c["words"] = words(" ".join(c["lines"]))
        c["grade"] = wr.fk_grade(" ".join(c["lines"]))
        fr = Counter(p["rule"] for p in c["first_problems"])
        now = Counter(p["rule"] for p in c["problems"])
        c["fixed"] = sorted((fr - now).elements())
    # eligible: no hard errors and no fact-number violation; writing tells left over only lower the rank
    hard = {"length", "incomplete-end", "number-not-in-facts", "long-first-line"}
    ok = [c for c in pool if not any(p["rule"] in hard for p in c["problems"])]
    if ok:
        sc = cli.json_step("hooks_score", score_prompt(d, ok), SCORE_SCHEMA, max_tokens=4000)
        for s in sc["scores"]:
            i = int(s["n"]) - 1
            if 0 <= i < len(ok):
                ok[i]["score"] = {k: s[k] for k in ("hook", "clarity", "faithful", "sound", "killers", "reject", "unsupported", "why")}
    for c in ok:
        s = c.get("score")
        if not s or s["reject"]:
            c["total"] = None
            continue
        killers = [k for k in s["killers"] if k.strip()]
        c["total"] = round(s["hook"] * 0.4 + s["clarity"] * 0.2 + s["faithful"] * 0.2 + s["sound"] * 0.2
                           - 0.5 * len(killers) - 0.5 * len(c["problems"]), 2)
    ranked = sorted([c for c in ok if c.get("total") is not None and c["score"]["clarity"] >= 6],
                    key=lambda c: (len(c["problems"]) > 0, -c["total"], -c["score"]["hook"]))
    orig = d["narration"]
    return {"id": d.get("id"), "title": d["title"], "channel": d.get("channel") or "escapevelocity",
            "original": {"lines": orig, **wr.report(orig, facts_text)},
            "best": ranked[:2], "candidates": pool}


def md(results: list[dict]) -> str:
    o = ["# Writing sprint: original vs best 2 (LunaRoute glm-5.3)", "",
         f"Checker: lab/explain/writing_rules.py (no model). Hard rules: {MIN_WORDS}-{MAX_WORDS} words, first line < 10 "
         "words, numbers only from the facts. Writing rules: AI tells (humanizer, anti-ai-writing), audio-only "
         f"references, Flesch-Kincaid grade <= {wr.MAX_GRADE:g}, sentences <= {wr.MAX_SENTENCE_WORDS} words, last "
         "line loops to the first. Candidates with violations got one rewrite with their own list. "
         "Total = 0.4 hook + 0.2 clarity + 0.2 faithful + 0.2 sound - 0.5 per hook killer - 0.5 per leftover "
         f"violation. Seconds at {WPS} words/s.", ""]
    found, fixed, left = Counter(), Counter(), Counter()
    for r in results:
        for c in r["candidates"]:
            found.update(p["rule"] for p in c["first_problems"])
            fixed.update(c.get("fixed", []))
            left.update(p["rule"] for p in c["problems"])
        found.update(p["rule"] for p in r["original"]["violations"])
    o += ["## Which rules caught most problems (all first drafts + the 4 originals)", "",
          "| rule | found | fixed by rewrite | still left |", "|---|---|---|---|"]
    o += [f"| {k} | {n} | {fixed.get(k, 0)} | {left.get(k, 0)} |" for k, n in found.most_common()] + [""]
    for r in results:
        og = r["original"]
        o += [f"## {r['title']} ({r['channel']})", "",
              f"**Original** ({og['words']} words, ~{og['words'] / WPS:.0f} s, grade {og['grade']})", ""]
        o += [f"> {ln}" for ln in og["lines"]] + [""]
        o += ["Violations: " + ("none" if not og["violations"] else wr.summary(og["violations"])), ""]
        if r.get("error"):
            o += [f"_Failed: {r['error']}_", ""]
        if not r["best"]:
            o += ["_No candidate passed the rules and the fact check._", ""]
        for k, c in enumerate(r["best"], 1):
            s = c["score"]
            o += [f"**Best {k}: {c['angle']}** ({c['words']} words, ~{c['words'] / WPS:.0f} s, grade {c['grade']}) "
                  f"total {c['total']} (hook {s['hook']}, clarity {s['clarity']}, faithful {s['faithful']}, "
                  f"sound {s['sound']}; killers: {', '.join(s['killers']) or 'none'})", ""]
            o += [f"> {ln}" for ln in c["lines"]] + [""]
            o += ["Violations found in first draft: " + (wr.summary(c["first_problems"]) or "none"), "",
                  "Fixed by rewrite: " + (", ".join(c["fixed"]) or "nothing needed"), "",
                  "Still left: " + (wr.summary(c["problems"]) or "none"), "", f"_Judge: {s['why']}_", ""]
            if c.get("rewritten"):
                o += ["<details><summary>First draft</summary>", ""] + [f"> {ln}" for ln in c["first_lines"]] + ["", "</details>", ""]
        dropped = [c for c in r["candidates"] if c not in r["best"]]
        if dropped:
            o += ["<details><summary>Other candidates</summary>", ""]
            for c in dropped:
                s = c.get("score") or {}
                why = wr.summary(c["problems"]) or ("judge rejected: " + ", ".join(s.get("unsupported", [])) if s.get("reject")
                                                    else f"total {c.get('total')}, clarity {s.get('clarity')}")
                o.append(f"- ({c['words']} w) {c['lines'][0]} -- {why}")
            o += ["", "</details>", ""]
    return "\n".join(o)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--out", default="out/writing-sprint")
    ap.add_argument("--name", default="writing")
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
        facts_text = " ".join(f["claim"] for f in d["facts"])
        try:
            r = run_video(cli, d)
        except StepFailed as e:
            failed += 1
            print(f"{p}: FAILED {e}", file=sys.stderr)
            r = {"id": d.get("id"), "title": d["title"], "channel": d.get("channel") or "escapevelocity", "error": str(e),
                 "original": {"lines": d["narration"], **wr.report(d["narration"], facts_text)}, "best": [], "candidates": []}
        results.append(r)
        print(f"{p}: {len(r['best'])} best of {len(r['candidates'])} candidates")
    (out / f"{a.name}.json").write_text(json.dumps(results, indent=1, ensure_ascii=False))
    (out / f"{a.name}.md").write_text(md(results))
    print((out / f"{a.name}.md").read_text())
    return 1 if failed == len(results) else 0


if __name__ == "__main__":
    sys.exit(main())
