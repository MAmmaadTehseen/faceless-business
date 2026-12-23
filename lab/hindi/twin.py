"""lab/hindi/twin.py: the Hindi twin of a finished English explain Short (owner 2026-12-23).

Same pictures, narration translated to everyday Hindi (Hindustani, understood by Urdu speakers too) and spoken in the
owner's own cloned voice (lab/hindi/voices.json; his recording is fetched from the private store at run time and never
committed). Captions follow the Hindi speech; labels inside the pictures stay as they were.

  python lab/hindi/twin.py --data lab/explain/<id>.json --twin hiddenpowershindi
    -> lab/explain/<id>-hi.json, lab/out/explain-<id>-hi/{final.mp4, checks.json, twin.json}

Steps (all free LunaRoute models; the English Short already passed its fact checks and the judge):
1. translate: every beat's line, the title, description and end question. Numbers are written as Hindi words for the
   voice; facts, names and numbers must stay exactly the same.
2. check: a second call translates the Hindi back to English and lists any fact, number or name that changed; one
   retry with those notes, then the twin is dropped.
3. render with lab/explain/build.py (same layout, the Hindi voice sets the timing), then the usual automatic checks.
twin.json says ok true/false and why. Nothing here posts.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path.insert(0, str(LAB / "kit"))
import llm  # noqa: E402

os.environ.setdefault("LAB_STEP_HINDI", "lunaroute:glm-5.3")
os.environ.setdefault("LAB_STEP_HINDICHECK", "lunaroute:glm-5.3")
DEVA = re.compile(r"[\u0900-\u097F]")
LATIN_WORD = re.compile(r"[A-Za-z]{3,}")
# checks that measure English habits, not the twin: the Hindi hook can take a little longer to say
ALLOW_FAIL = {"hook_said_<=4s", "max_pause_<=0.6s"}   # Chatterbox breathes a little between Hindi sentences
INVIS = re.compile("[\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]")   # bidi/zero-width marks the model sometimes emits

SCHEMA = {"type": "object", "required": ["beats", "title", "description", "end_question"], "properties": {
    "beats": {"type": "array", "items": {"type": "string"}},
    "title": {"type": "string"}, "description": {"type": "string"}, "end_question": {"type": "string"}}}
CHECK_SCHEMA = {"type": "object", "required": ["back", "changed"], "properties": {
    "back": {"type": "array", "items": {"type": "string"}},
    "changed": {"type": "array", "items": {"type": "string"}}}}

RULES = """Translate this YouTube Short from English into everyday spoken Hindi (Hindustani: the simple words people use
at home in Delhi or Lahore, understood by Urdu speakers too; avoid heavy Sanskrit words, write in Devanagari).
Rules:
- One Hindi line per English line, same order, same count ({n} lines). Each line short and natural to say out loud,
  about as many words as the English line (at most 30% more): it is spoken over the same picture.
- Keep every fact, name and number exactly. Write numbers and units as Hindi WORDS (80 -> अस्सी, 1,260 -> एक हज़ार दो सौ
  साठ, 37 °C -> सैंतीस डिग्री सेल्सियस), never digits, because a voice reads these lines.
- A count of times is "बार" (बारह बार, अस्सी बार), never "मार". Sentences end with "।" or "?"; the last line ends on
  ONE short question to the viewer (at most 12 words), like the English one.
- Names of people, places, animals and things: the usual Hindi name, or the English name written in Devanagari.
- No English words in Latin letters in the lines. No added facts, jokes or opinions.
- title: a Hindi YouTube title in Devanagari (digits are fine here), keep any emoji and #hashtags, under 90 characters.
- description: the Hindi description (digits fine), keep links and #hashtags as they are.
- end_question: the closing question in Hindi (numbers as words).
Return JSON: {{"beats": [...], "title": "...", "description": "...", "end_question": "..."}}"""


def translate(c: llm.Client, d: dict, notes: list[str]) -> dict:
    lines = [b["say"].strip() for b in d["beats"]]
    src = {"lines": lines, "title": d.get("title", ""), "description": d.get("description", ""),
           "end_question": d.get("end_question", "")}
    p = RULES.format(n=len(lines)) + "\n\nEnglish:\n" + json.dumps(src, ensure_ascii=False, indent=1)
    if notes:
        p += "\n\nA checker found these changes in your last translation; fix them:\n- " + "\n- ".join(notes)

    def check(o):
        errs = []
        if len(o["beats"]) != len(lines):
            errs.append(f"need exactly {len(lines)} lines, got {len(o['beats'])}")
        for i, t in enumerate(o["beats"]):
            if not DEVA.search(t):
                errs.append(f"line {i + 1} is not in Devanagari")
            if re.search(r"\d", t):
                errs.append(f"line {i + 1} has digits; write numbers as Hindi words")
            if LATIN_WORD.search(t):
                errs.append(f"line {i + 1} has English words in Latin letters")
            en_n, hi_n = len(lines[i].split()) if i < len(lines) else 0, len(t.split())
            cap = max(en_n + 3, round(en_n * 1.3))
            if en_n and hi_n > cap:   # each line is said over the same picture: a long Hindi line holds it too long
                errs.append(f"line {i + 1} has {hi_n} words; say it in at most {cap} (the English has {en_n})")
        if not DEVA.search(o["title"]):
            errs.append("title is not in Hindi")
        return errs
    o = c.json_step("hindi", p, SCHEMA, max_tokens=4000, check=check)
    o["beats"] = [INVIS.sub("", t).strip() for t in o["beats"]]
    for k in ("title", "description", "end_question"):
        o[k] = INVIS.sub("", o.get(k) or "").strip()
    return o


def back_check(c: llm.Client, d: dict, hi: dict) -> list[str]:
    en = [b["say"].strip() for b in d["beats"]]
    p = ("Below are English lines of a Short and their Hindi translation. First translate each Hindi line back to "
         "English literally (\"back\", one per line). Then list only real FACT errors (\"changed\": short notes naming "
         "the line): a number, unit, date or name that is different or missing, or a claim about the world that is "
         "added, dropped or made false. NOT errors: other words for the same thing (hum/buzz, plunge/hit), dropped or "
         "added small words, interjections ('No,'), emphasis, tone, tense or mood of the closing question to the "
         "viewer, or a picture word that the Hindi line still implies. Return an empty list when the facts match.\n\n"
         + json.dumps({"english": en, "hindi": hi["beats"], "end_question_en": d.get("end_question", ""),
                       "end_question_hi": hi["end_question"]}, ensure_ascii=False, indent=1))
    r = c.json_step("hindicheck", p, CHECK_SCHEMA, max_tokens=3000)
    return [x for x in r["changed"] if x.strip()]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--twin", required=True, help="twin channel key in lab/hindi/voices.json")
    a = ap.parse_args()
    d = json.loads(a.data.read_text())
    did = d["id"] + "-hi"
    out = LAB / "out" / f"explain-{did}"
    out.mkdir(parents=True, exist_ok=True)
    rep: dict = {"id": did, "source": d["id"], "twin": a.twin, "ok": False}

    def done(ok: bool, why: str) -> int:
        rep.update(ok=ok, why=why)
        (out / "twin.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False))
        print(json.dumps(rep, indent=1, ensure_ascii=False)[:3000], flush=True)
        return 0

    voices = json.loads((HERE / "voices.json").read_text())
    if a.twin not in voices:
        return done(False, f"no voice for {a.twin}")
    c = llm.Client(out, max_usd=0.0)
    notes: list[str] = []
    hi = None
    for attempt in range(2):
        try:
            hi = translate(c, d, notes)
        except llm.StepFailed as e:
            return done(False, f"translation failed: {e}"[:600])
        try:
            notes = back_check(c, d, hi)
        except llm.StepFailed as e:
            return done(False, f"translation check failed: {e}"[:600])
        rep.setdefault("checks", []).append({"attempt": attempt + 1, "changed": notes})
        if not notes:
            break
    if notes:
        return done(False, "translation changed facts: " + "; ".join(notes)[:600])

    h = json.loads(json.dumps(d))
    h["id"], h["lang"], h["voice_channel"] = did, "hi", a.twin
    for b, t in zip(h["beats"], hi["beats"]):
        b["say"] = t.strip()
    h["title"], h["description"], h["end_question"] = hi["title"].strip(), hi["description"].strip(), hi["end_question"].strip()
    tags = [t for t in h.get("hashtags", []) if t]
    h["hashtags"] = tags + [t for t in ("#hindi", "#shorts") if t not in tags]
    (LAB / "explain" / f"{did}.json").write_text(json.dumps(h, indent=1, ensure_ascii=False))
    rep["hindi"] = {"title": h["title"], "beats": [b["say"] for b in h["beats"]], "end_question": h["end_question"]}

    r = subprocess.run([sys.executable, "build.py", did, "all"], cwd=LAB / "explain", capture_output=True, text=True,
                       timeout=5400)
    print((r.stdout or "")[-4000:], (r.stderr or "")[-3000:], flush=True)
    if r.returncode or not (out / "final.mp4").exists():
        return done(False, f"render failed: {((r.stdout or '')[-300:] + ' | ' + (r.stderr or '')[-700:])}")
    tm = json.loads((out / "timings.json").read_text()) if (out / "timings.json").exists() else []
    engines = {t.get("engine", "") for t in (tm if isinstance(tm, list) else tm.get("paras", []))}
    rep["engines"] = sorted(engines)
    if not engines or any(not e.startswith("chatterbox") for e in engines):
        return done(False, f"not the owner's voice: {sorted(engines)}")
    checks = json.loads((out / "checks.json").read_text())
    bad = [k for k, v in checks.items() if isinstance(v, dict) and v.get("ok") is False and k not in ALLOW_FAIL]
    rep["failed_checks"] = {k: checks[k].get("value") for k in bad}
    if bad:
        return done(False, "checks failed: " + ", ".join(bad))
    return done(True, "passed")


if __name__ == "__main__":
    raise SystemExit(main())
