"""lab/chant/daily.py: tier B. One word -> data file -> voices -> render -> checks -> AI judge -> result.json.

  python lab/chant/daily.py --word water [--id water] [--max-usd 0.60] [--bpm 80]

Steps (provider:model from lab/kit/llm_config.json, env LAB_STEP_<NAME> overrides one step):
  words   (lunaroute:glm-5.3, thinking off)  native / guide / tts_text for es fr it hi ja
  verify  (anthropic:claude-sonnet-5-5)       a different model checks every translation; any disagreement fails
  picture (anthropic:claude-opus-5-5)         simple flat shape data of the thing
  hook, title (anthropic:claude-opus-5-5)     hook line; title, description, hashtags
  judge   (anthropic:claude-opus-5-5 vision)  contact sheet; pass needs score >= 75 and no blocking defect
No publishing, no database. Keys from the environment only. Stops at --max-usd.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "kit")]
import build as B  # noqa: E402
from llm import BudgetExceeded, Client, StepFailed  # noqa: E402

LANGS = [("es", "Spanish"), ("fr", "French"), ("it", "Italian"), ("hi", "Hindi"), ("ja", "Japanese")]
SCHEMA = json.loads((HERE / "schema.json").read_text())
LANG_ITEM = SCHEMA["properties"]["languages"]["items"]


def words_check(obj):
    errs = []
    got = [x.get("code") for x in obj.get("languages", [])]
    if got != [c for c, _ in LANGS]:
        errs.append(f"languages must be exactly in order {[c for c, _ in LANGS]}, got {got}")
    for x in obj.get("languages", []):
        if x.get("code") == "hi" and B.script_of(x.get("native", "")) != "deva":
            errs.append("hi native must be Devanagari")
        if x.get("code") == "ja":
            if B.script_of(x.get("native", "")) != "cjk":
                errs.append("ja native must be Japanese script")
            if not re.fullmatch(r"[぀-ゟ゠-ヿー]+", x.get("tts_text", "")):
                errs.append("ja tts_text must be kana only (hiragana/katakana reading)")
        if x.get("code") in ("es", "fr", "it") and x.get("tts_text") != x.get("native"):
            errs.append(f"{x.get('code')} tts_text must equal native")
    return errs


def run(args) -> dict:
    wid = args.id or re.sub(r"[^a-z0-9]+", "-", args.word.lower()).strip("-")
    out = B.LAB / "out" / f"chant-{wid}"
    out.mkdir(parents=True, exist_ok=True)
    cli = Client(out, max_usd=args.max_usd)
    result: dict = {"id": wid, "word": args.word, "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    t0 = time.time()

    # 1) words
    wschema = {"type": "object", "required": ["languages"], "properties": {"languages": {
        "type": "array", "items": LANG_ITEM}}}
    wl = ", ".join(f"{c} ({n})" for c, n in LANGS)
    words = cli.json_step("words", (
        f"Everyday English word: '{args.word}'. Give the single most common everyday translation a native speaker "
        f"would say for it in these languages, in this order: {wl}.\n"
        "For each: code; name (English name of the language); native (the word in its usual native script, "
        "lowercase for Latin scripts, no article; Hindi in Devanagari; Japanese in its usual written form, kanji if "
        "that is usual); guide (an English-reader pronunciation guide, Latin letters and hyphens only, stressed "
        "syllable in CAPITALS, at most 18 characters); tts_text (exactly what a TTS voice for that language should "
        "read: equal to native for es/fr/it, Devanagari for hi, kana-only reading for ja). Exactly 5 entries."),
        wschema, max_tokens=1500, check=words_check)
    langs = words["languages"]

    # 2) independent verification with a different model
    vschema = {"type": "object", "required": ["items"], "properties": {"items": {"type": "array", "items": {
        "type": "object", "required": ["code", "agree", "note"], "properties": {
            "code": {"type": "string"}, "agree": {"type": "boolean"}, "note": {"type": "string"}}}}}}
    verify = cli.json_step("verify", (
        f"Check these translations of the everyday English word '{args.word}'. For each language say agree=true only "
        "if the native word is a correct, common everyday translation, the tts_text reads it correctly, and the "
        "pronunciation guide is a fair approximation. Otherwise agree=false with a short note.\n" +
        json.dumps(langs, ensure_ascii=False)), vschema, max_tokens=1200)
    disagree = [v for v in verify["items"] if not v["agree"]]
    if len(verify["items"]) != 5 or disagree:
        raise StepFailed(f"translation check disagreed: {disagree or verify['items']}")

    # 3) picture shape data
    pschema = {"type": "object", "required": ["picture"], "properties": {"picture": SCHEMA["properties"]["picture"]}}
    pic = cli.json_step("picture", (
        f"Draw '{args.word}' as a bold, flat-shaded, emoji-like icon made of simple SVG shapes in a 200x200 box "
        "(origin top-left, keep it inside roughly x 10-190, y 10-195). 8-30 shapes, painted in order (back to front): "
        "a soft ground shadow first, main forms, a darker shade shape on one side, a light highlight, a dark outline "
        "stroke (sw 4-6) on the main silhouette. Colours #RRGGBB. Shape keys: t (circle|ellipse|rect|path|polygon), "
        "fill, optional stroke, sw, opacity, cx, cy, r, rx, ry, x, y, w, h, d (absolute/relative path commands, numbers "
        "only), points, anim (none|bob|pulse|drip|spin; at most 3 animated small parts). It must read instantly as "
        f"'{args.word}' at 300 px. Also give picture.label (what it shows)."), pschema, max_tokens=4000)

    # 4) hook + title/description/hashtags
    hook = cli.json_step("hook", (
        f"Write the frame-0 hook for a Short that chants the English word '{args.word}' in Spanish, French, Italian, "
        f"Hindi and Japanese. Format exactly: '{args.word.upper()} in 5 languages?' unless a shorter, sharper question "
        "starting with the word in capitals is clearly better. At most 34 characters."),
        {"type": "object", "required": ["hook"], "properties": {"hook": SCHEMA["properties"]["hook"]}}, max_tokens=300)
    meta = cli.json_step("title", (
        f"YouTube Shorts metadata for a looping chant of '{args.word}' in 5 languages. Words: "
        + json.dumps([{k: x[k] for k in ("name", "native", "guide")} for x in langs], ensure_ascii=False) +
        "\nTitle: keyword first, at most 90 characters, no clickbait. Description: 1-3 plain sentences listing the "
        "five words. hashtags: 3-8, each '#' + letters/digits only, include #shorts."),
        {"type": "object", "required": ["title", "description", "hashtags"], "properties": {
            k: SCHEMA["properties"][k] for k in ("title", "description", "hashtags")}}, max_tokens=800)

    data = {"id": wid, "word": args.word.lower(), "bpm": args.bpm, "hook": hook["hook"], **meta,
            "languages": langs, "picture": pic["picture"]}
    errs = B.validate(data, SCHEMA)
    if errs:
        raise StepFailed(f"assembled data invalid: {errs[:5]}")
    (HERE / f"{wid}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False))
    result["data_file"] = f"lab/chant/{wid}.json"

    # 5) voices, render, automatic checks
    data, out = B.load(wid)
    B.build_audio(data, out)
    checks = B.video(data, out)
    result["checks_pass"] = checks["pass"]

    # 6) AI judge on the contact sheet
    jschema = {"type": "object", "required": ["score", "blocking", "notes"], "properties": {
        "score": {"type": "number", "minimum": 0, "maximum": 100},
        "blocking": {"type": "array", "items": {"type": "string"}}, "notes": {"type": "string"}}}
    judge = cli.json_step("judge", (
        "You judge a 9:16 YouTube Short from its 1-frame-per-second contact sheet (first image) and its frame 0 "
        "(second image). It chants one English word in five languages on a beat; two cartoon characters trade the "
        f"words; a card shows native script, a pronunciation guide and the language name. Word: '{data['word']}'. "
        f"Expected words: {json.dumps([(x['name'], x['native'], x['guide']) for x in data['languages']], ensure_ascii=False)}.\n"
        "Score 0-100 for professional quality and clarity for a scrolling viewer. blocking = list of defects that must "
        "stop release: letters touching a box or label, hands covering the picture, text overlapping art or other text, cropped or unreadable text, missing-glyph boxes, cut-off "
        "characters, a picture that does not show the word, wrong word, empty or broken frames. Empty list if none."),
        jschema, images=[out / "sheet.jpg", out / "frame0.png"], max_tokens=1200)
    result["judge"] = judge
    result["pass"] = bool(checks["pass"] and judge["score"] >= 75 and not judge["blocking"])
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--word", required=True)
    ap.add_argument("--id")
    ap.add_argument("--max-usd", type=float, default=0.60)
    ap.add_argument("--bpm", type=float, default=80)
    args = ap.parse_args()
    wid = args.id or re.sub(r"[^a-z0-9]+", "-", args.word.lower()).strip("-")
    out = B.LAB / "out" / f"chant-{wid}"
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    try:
        res = run(args)
    except (BudgetExceeded, StepFailed, SystemExit, Exception) as e:  # fail loudly, but always write result.json
        res = {"id": wid, "word": args.word, "pass": False, "error": f"{type(e).__name__}: {e}",
               "trace": traceback.format_exc()[-2000:]}
    costs = json.loads((out / "costs.json").read_text()) if (out / "costs.json").exists() else []
    res["usd"] = round(sum(c.get("usd", 0) for c in costs), 4)
    res["seconds"] = round(time.time() - t0, 1)
    (out / "result.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in res.items() if k != "trace"}, indent=1, ensure_ascii=False))
    sys.exit(0 if res.get("pass") else 1)


if __name__ == "__main__":
    main()
