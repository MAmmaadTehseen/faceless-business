"""lab/chant/daily.py: tier B. One word -> data file -> voices -> render -> checks -> AI judge -> result.json.

  python lab/chant/daily.py --word water [--id water] [--max-usd 0.60] [--bpm 80] [--variant classic|guess3|ab]

Variant (growth sprint A A/B, 2026-12-11): --variant, else env CHANT_VARIANT, else setting `chant_variant`
(classic | guess3 | ab = alternate by UTC day), else classic. classic is today's format; guess3 = 3 languages, ~12 s,
"guess the language" opening (lab/chant/build.py structure()). The chosen arm is saved as data/result "variant".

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
import os
import re
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "kit")]
import build as B  # noqa: E402
from llm import BudgetExceeded, Client, StepFailed  # noqa: E402
from passmark import pass_score  # noqa: E402

PASS_SCORE = pass_score()

# The pool: each Short chants 5 of these 10; pick_langs rotates them so every language appears about equally.
POOL = [("es", "Spanish"), ("fr", "French"), ("it", "Italian"), ("hi", "Hindi"), ("ja", "Japanese"),
        ("zh", "Mandarin"), ("de", "German"), ("pt", "Portuguese"), ("ru", "Russian"), ("ar", "Arabic")]
LANGS = POOL[:5]   # set per run by pick_langs()
COUNTS = HERE / "lang_counts.json"
AR_CREDIT = ("Arabic voice: Piper ar_JO-clartts-medium, trained on the ClArTTS dataset (MBZUAI), "
             "licensed CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).")
LATIN_SAME = ("es", "fr", "it", "de", "pt")   # tts_text must equal native


def pick_langs(run_id: str, counts: dict | None = None, n: int = 5) -> list[tuple[str, str]]:
    """Least-used n (5; guess3: 3) languages first (lang_counts.json, updated only on pass); ties broken by a hash of the run id.
    Returned in pool order, so the chant order stays stable for a given set."""
    import hashlib
    counts = counts if counts is not None else (json.loads(COUNTS.read_text()) if COUNTS.exists() else {})
    key = lambda c: (counts.get(c, 0), hashlib.sha256(f"{run_id}:{c}".encode()).hexdigest())  # noqa: E731
    chosen = sorted((c for c, _ in POOL), key=key)[:n]
    return [x for x in POOL if x[0] in chosen]


def guess3_weak(word: str, langs: list[dict]) -> str | None:
    """guess3 is a quiz: a word spelled the same as the English one, or the same in two of the three languages, gives the
    viewer nothing to guess (sample run 48739996889: 'piano' was 'piano' in English, Spanish and Portuguese). Free; the
    next word is tried."""
    import unicodedata
    plain = lambda s: "".join(ch for ch in unicodedata.normalize("NFKD", str(s)) if not unicodedata.combining(ch)).casefold().strip()  # noqa: E731
    nat = [plain(x.get("native", "")) for x in langs]
    if plain(word) in nat:
        return f"guess3: '{word}' is spelled the same as English in one language; nothing to guess"
    if len(set(nat)) < len(nat):
        return f"guess3: '{word}' is spelled the same in two languages; nothing to guess"
    return None


def names() -> str:
    n = [x for _, x in LANGS]
    return ", ".join(n[:-1]) + " and " + n[-1]
SCHEMA = json.loads((HERE / "schema.json").read_text())
LANG_ITEM = SCHEMA["properties"]["languages"]["items"]


def words_check(obj):
    errs = []
    got = [x.get("code") for x in obj.get("languages", [])]
    if got != [c for c, _ in LANGS]:
        errs.append(f"languages must be exactly in order {[c for c, _ in LANGS]}, got {got}")
    for x in obj.get("languages", []):
        c, nat, tts = x.get("code"), x.get("native", ""), x.get("tts_text", "")
        if c == "hi" and B.script_of(nat) != "deva":
            errs.append("hi native must be Devanagari")
        if c == "zh":
            if B.script_of(nat) != "cjk" or re.search(r"[぀-ヿ]", nat) or not re.fullmatch(r"[一-鿿]+", nat):
                errs.append("zh native must be simplified Chinese characters only (no kana, no pinyin)")
            if tts != nat:
                errs.append("zh tts_text must equal native")
        if c == "ru":
            if not re.fullmatch(r"[Ѐ-ӿ]+", nat):
                errs.append("ru native must be one Cyrillic word, lowercase, no Latin letters")
            if tts != nat:
                errs.append("ru tts_text must equal native")
        if c == "ar":
            harakat = re.compile(r"[\u064B-\u0652\u0670]")
            if not re.fullmatch(r"[\u0621-\u064A]+", nat) or B.script_of(nat) != "arabic":
                errs.append("ar native must be one Modern Standard Arabic word in Arabic letters, without short-vowel marks")
            if not re.fullmatch(r"[\u0621-\u064A\u064B-\u0652\u0670]+", tts) or harakat.sub("", tts) != nat:
                errs.append("ar tts_text must be the native word, optionally with short-vowel marks (harakat) added, nothing else")
        if c in ("de", "pt") and B.script_of(nat) != "latin":
            errs.append(f"{c} native must be in Latin letters")
        if x.get("code") == "ja":
            if B.script_of(x.get("native", "")) != "cjk":
                errs.append("ja native must be Japanese script")
            if not re.fullmatch(r"[぀-ゟ゠-ヿー]+", x.get("tts_text", "")):
                errs.append("ja tts_text must be kana only (hiragana/katakana reading)")
        if x.get("code") in LATIN_SAME and x.get("tts_text") != x.get("native"):
            errs.append(f"{x.get('code')} tts_text must equal native")
    for x in obj.get("languages", []):
        for syl in x.get("guide", "").replace(" ", "-").split("-"):
            if syl and not re.search(r"[aeiouy]", syl, re.I):
                errs.append(f"{x.get('code')} guide '{x['guide']}': part '{syl}' has no vowel; join it to its neighbour (write 'doodh', not 'DOOD-h')")
    return errs


def wordprompt(word: str) -> str:
    wl = ", ".join(f"{c} ({n})" for c, n in LANGS)
    return (
        f"Everyday English word: '{word}'. Give the single most common everyday translation a native speaker "
        f"would say for it in these languages, in this order: {wl}.\n"
        "For each: code; name (English name of the language); native (the word in its usual native script, "
        "lowercase for Latin and Cyrillic scripts, no article (German: the noun alone, capitalised as German writes it); "
        "Hindi in Devanagari; Mandarin in simplified Chinese characters; Russian in Cyrillic; Arabic in Arabic script (Modern Standard Arabic, no short-vowel marks in native); "
        "Japanese in its usual written form, kanji if "
        "that is usual); guide (an English-reader pronunciation guide, Latin letters and hyphens only, stressed "
        "syllable in CAPITALS, at most 18 characters); tts_text (exactly what a TTS voice for that language should "
        "read: equal to native for es/fr/it/de/pt/zh/ru; for ar the native word with full short-vowel marks (harakat) so the voice reads it correctly; Devanagari for hi, kana-only reading for ja). Mandarin guide: "
        "a pinyin-like English reading without tone marks. Guides: every part between "
        "hyphens needs a vowel; a one-syllable word has no hyphen (write 'doodh', not 'DOOD-h'). Exactly 5 entries.").replace(
            "Exactly 5 entries", f"Exactly {len(LANGS)} entries")


COVER_W, COVER_H = 1080, 1920


def make_cover(cli, data, out: Path) -> Path:
    """Model-written HTML cover rendered by Chrome: no scripts, no network. Raises on any failure."""
    import base64
    import shutil
    import subprocess
    import tempfile
    from PIL import Image
    svg = cli.call("cover", (
        f"Draw one huge, richly shaded, colourful illustration of '{data['word']}' as a single inline SVG: "
        "<svg viewBox=\"0 0 900 900\">...</svg>. Bold outlines, gradients, highlights, a soft shadow, instantly recognisable. "
        "Fill about 85% of the box, keep everything inside it, centred, transparent background. No text, no letters, no "
        "people, no flags, no scripts, no external files. Output only the SVG."), None, 10000)
    m = re.search(r"<svg\b.*</svg>", svg, re.S | re.I)
    if not m:
        raise StepFailed("cover: no SVG")
    art = re.sub(r"<script.*?</script>|<foreignObject.*?</foreignObject>|<text\b.*?</text>|</?(script|iframe|image|a)\b[^>]*>|\son\w+\s*=\s*(\"[^\"]*\"|'[^']*')", "", m.group(), flags=re.S | re.I)
    art = re.sub(r"<use\b(?![^>]*href=[\"']#)[^>]*>", "", art, flags=re.I)  # shapes reused inside the drawing are fine
    import html as H
    word, rest = data["word"].upper(), data["hook"]
    rest = rest[len(word):].strip() if rest.upper().startswith(word) else f"in {len(data['languages'])} languages?"
    size = B.fit(word, 840, 260, 90)
    sub = B.fit(rest, 840, 120, 60)
    font = base64.b64encode((B.REPO / "assets/fonts/ofl/Poppins-ExtraBold.ttf").read_bytes()).decode()
    # the title is always drawn by code in its own zone, so art can never cover it
    html = f"""<meta charset="utf-8"><style>@font-face{{font-family:Cover;src:url(data:font/ttf;base64,{font})}}
*{{margin:0;box-sizing:border-box}}body{{width:1080px;height:1920px;overflow:hidden;position:relative;font-family:Cover;text-align:center;
background:radial-gradient(circle at 50% 56%,#FFD76A 0,#FF8A3D 28%,#E0418B 58%,#3B1D8F 100%)}}
.t{{position:absolute;left:90px;width:900px;color:#fff;line-height:1.1;-webkit-text-stroke:14px #1B0F3B;paint-order:stroke fill}}
.a{{position:absolute;left:105px;top:640px;width:870px;height:870px;overflow:hidden}}.a svg{{width:870px!important;height:870px!important}}</style>
<div class="t" style="top:150px;font-size:{size}px;color:#FFE34D">{H.escape(word)}</div>
<div class="t" style="top:{170 + int(size * 1.1)}px;font-size:{sub}px">{H.escape(rest)}</div><div class="a">{art}</div>"""
    chrome = next((c for c in ("google-chrome", "chromium", "chromium-browser") if shutil.which(c)), None)
    if not chrome:
        raise StepFailed("no Chrome for the cover")
    page, png = out / "cover.html", out / "cover_model.png"
    page.write_text(html)
    prof = tempfile.mkdtemp()
    try:
        subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
                        "--host-resolver-rules=MAP * 127.0.0.1", f"--window-size={COVER_W},{COVER_H}",
                        f"--user-data-dir={prof}", f"--screenshot={png}", page.resolve().as_uri()],
                       check=True, timeout=90, capture_output=True)
    finally:
        shutil.rmtree(prof, ignore_errors=True)
    im = Image.open(png).convert("RGB")
    if im.size != (COVER_W, COVER_H) or len(set(im.resize((40, 70)).getdata())) < 40:
        raise StepFailed(f"cover is the wrong size or nearly blank: {im.size}")
    return png


WSCHEMA = {"type": "object", "required": ["languages"], "properties": {"languages": {"type": "array", "items": LANG_ITEM}}}
VSCHEMA = {"type": "object", "required": ["items"], "properties": {"items": {"type": "array", "items": {
    "type": "object", "required": ["code", "agree", "note"], "properties": {
        "code": {"type": "string"}, "agree": {"type": "boolean"}, "note": {"type": "string"}}}}}}


def _lessons() -> str:
    import lessons   # lab/kit/lessons.py: why recent Ten Tongues Shorts failed (written by scripts/lab_retry.py)
    return lessons.prompt("tentongues")


def pick_words(cli, args) -> list[str]:
    used = json.loads((HERE / "used.json").read_text()) if (HERE / "used.json").exists() else []
    # words that already made a Short fail its checks (e.g. 'eye': the ASR check hears 'ojo' as '¡No jod!') never return
    used = used + [w for w in (json.loads((HERE / "failed.json").read_text()) if (HERE / "failed.json").exists() else [])
                   if w not in used]
    import suggest   # lab/kit/suggest.py: viewer ideas from comments (skipped quietly without Supabase env)
    sug = [x.lower() for x in suggest.new_topics("tentongues") if re.fullmatch(r"[A-Za-z]{3,9}", x) and x.lower() not in used]
    args.suggested = sug
    def ok(o):
        w = [x.lower() for x in o["words"]]
        errs = [f"'{x}' was used before" for x in w if x in used] + [f"'{x}' is not one plain word" for x in w if not re.fullmatch(r"[a-z]{3,9}", x)]
        return errs + (["give 6 different words"] if len(set(w)) < 6 else [])
    got = cli.json_step("pick", (
        f"Pick 6 everyday English nouns for a language Short (theme: {args.theme}). Each must be one concrete thing that is "
        "easy to draw as an icon, known worldwide, with one obvious, short everyday word in Spanish, French, Italian, Hindi "
        "and Japanese. Prefer simple, iconic, visual nouns: nature and sky (moon, star, sun, rain, tree), animals (bird, cat, "
        "fish), the body (hand, eye), food staples that mean the same everywhere (rice, egg, apple), home objects (door, cup); "
        "avoid vehicles, abstract ideas and words whose meaning changes by culture (our Shorts: moon, star and bird drew "
        "5-7x the views of car; no food whose meaning changes by culture, such as bread). Prefer words that are 2 or more "
        "syllables in most of the languages (one-syllable words like 'eye' are hard to hear and fail the listening check). Order by how many people would search "
        f"'how to say it in other languages'. Never use: {', '.join(used)}." + (
            f" Viewers asked or people search for these words: {', '.join(sug)}. Put any that fit every rule above first, spelled exactly." if sug else "")
            + _lessons()).replace(
            "Spanish, French, Italian, Hindi and Japanese", names()),
        {"type": "object", "required": ["words"], "properties": {"words": {"type": "array", "items": {"type": "string"}}}},
        max_tokens=3000, check=ok)   # free GLM: 600 and 1200 were cut off (12-14..12-17), each costing a second call
    return [x.lower() for x in got["words"][:6]]


def checked_words(cli, word, result):
    langs = cli.json_step("words", wordprompt(word), WSCHEMA, max_tokens=1500, check=words_check)["languages"]
    for attempt in (1, 2):
        doubts = []
        for step in ("verify2", "verify"):  # the free checker goes first, so its failures cost nothing
            items = cli.json_step(step, (
                f"Check these translations of the everyday English word '{word}', shown with a picture of it. agree=true only "
                "if a native speaker would by default use this word for that picture (same everyday meaning, not narrower), "
                "the tts_text reads it correctly, and the pronunciation guide is a fair help for English readers. Otherwise "
                f"agree=false with a short note. All {len(LANGS)} languages.\n" + json.dumps(langs, ensure_ascii=False)), VSCHEMA, max_tokens=6000 if step == "verify2" else 1200)["items"]
            if sorted(v["code"] for v in items) != sorted(c for c, _ in LANGS):
                raise StepFailed(f"{step} did not check all {len(LANGS)} languages")
            doubts += [{"by": step, **v} for v in items if not v["agree"]]
        result.setdefault("checks", []).append({"word": word, "attempt": attempt, "doubts": doubts})
        if not doubts:
            return langs
        if attempt == 1:
            langs = cli.json_step("words", wordprompt(word) + "\n\nYour last answer was:\n" + json.dumps(langs, ensure_ascii=False) +
                                  "\nExperts objected:\n" + json.dumps(doubts, ensure_ascii=False) +
                                  "\nFix those languages only, keep the others unchanged.", WSCHEMA, max_tokens=1500, check=words_check)["languages"]
    raise StepFailed(f"translation doubts remain: {doubts}")


def choose_variant(flag: str = "", setting=None, day: int | None = None) -> str:
    """--variant, else env CHANT_VARIANT, else setting chant_variant, else 'guess3' (growth round 2026-12-17: guess3
    passed YouTube's first test 4 of 6 and made the best Short so far; set chant_variant to 'classic' or 'ab' to change
    it). 'ab' alternates by UTC day (even day classic, odd day guess3)."""
    import os
    v = (flag or os.environ.get("CHANT_VARIANT", "") or "").strip().lower()
    if not v:
        if setting is None:
            sys.path.insert(0, str(HERE.parent / "kit"))
            import suggest
            setting = suggest.setting("chant_variant", "guess3")
        v = str(setting or "guess3").strip().lower()
    if v == "ab":
        day = day if day is not None else int(time.time() // 86400)
        v = "guess3" if day % 2 else "classic"
    return v if v in B.VARIANTS else "classic"


def run(args) -> dict:
    global LANGS
    wid = args.id
    variant = args.variant_chosen
    S = B.structure({"variant": variant})
    LANGS = pick_langs(wid, n=S["n"])
    out = B.LAB / "out" / f"chant-{wid}"
    cli = Client(out, max_usd=args.max_usd)
    result: dict = {"id": wid, "word": args.word, "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "languages": [c for c, _ in LANGS], "variant": variant, "experiment_arm": f"chant-{variant}"}
    t0 = time.time()

    # 1) choose a word and translate it; a doubtful or too long word is dropped and the next one is tried
    result["rejected"] = []
    for word in ([args.word] if args.word else pick_words(cli, args)):
        try:
            langs = checked_words(cli, word, result)
            if variant == "guess3" and (why := guess3_weak(word, langs)):
                raise StepFailed(why)
            try:
                trial = {**json.loads((HERE / "water.json").read_text()), "id": wid, "word": word, "languages": langs, "bpm": args.bpm,
                         "variant": variant}
                B.build_audio(trial, out)  # voices first: free, and proves every word fits the beat
            except SystemExit as e:
                raise StepFailed(f"voice: {e}") from None
            break
        except StepFailed as e:
            result["rejected"].append({"word": word, "why": str(e)[:400]})
            print("rejected", word, str(e)[:200], flush=True)
    else:
        raise StepFailed(f"no word passed: {result['rejected']}")
    args.word = result["word"] = word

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
    if variant == "guess3":   # the opening is the quiz card; the hook text is fixed (no paid call)
        hook = {"hook": f"{args.word.upper()} in 3 languages?"}
    else:
        hook = cli.json_step("hook", (
            f"Write the frame-0 hook for a Short that chants the English word '{args.word}' in {names()}. Format exactly: '{args.word.upper()} in 5 languages?' unless a shorter, sharper question "
            "starting with the word in capitals is clearly better. At most 34 characters."),
            {"type": "object", "required": ["hook"], "properties": {"hook": SCHEMA["properties"]["hook"]}}, max_tokens=300)
    sys.path.insert(0, str(HERE.parent / "kit"))
    import titles   # growth sprint A: one emoji, one niche hashtag, question form, banned-title rule
    fmt = (f"a 'guess the language' quiz Short: the word '{args.word}' is said in {names()} and the viewer guesses each "
           "language before it is named" if variant == "guess3" else f"a looping chant of '{args.word}' in 5 languages")
    meta = cli.json_step("title", (
        f"YouTube Shorts metadata for {fmt}. Words: "
        + json.dumps([{k: x[k] for k in ("name", "native", "guide")} for x in langs], ensure_ascii=False) +
        f"\nTitle: the English word '{args.word}' in it (people search for it), at most 70 characters; "
        + titles.prompt_rules("tentongues") + (" A quiz question fits well here, e.g. 'Can you guess all 3 languages?'."
                                               if variant == "guess3" else " e.g. 'How do you say moon in 5 languages?'.") +
        f" Description: 1-3 plain sentences listing the {len(langs)} words. hashtags: 3-8, each '#' + letters/digits only, include #shorts."),
        {"type": "object", "required": ["title", "description", "hashtags"], "properties": {
            k: SCHEMA["properties"][k] for k in ("title", "description", "hashtags")}}, max_tokens=1600,
        check=lambda o: titles.title_errors(o.get("title", ""), "tentongues"))

    sys.path.insert(0, str(HERE.parent / "explain"))
    import humanize   # free caption hygiene (instagram-agent-skill, MIT): em dashes, invisible chars, stock words
    meta["title"], meta["description"] = humanize.fix(meta["title"]), humanize.fix(meta["description"])
    if any(x["code"] == "ar" for x in langs):   # CC BY 4.0: the Arabic voice is credited in every description
        meta["description"] = meta["description"].rstrip() + "\n" + AR_CREDIT
    data = {"id": wid, "word": args.word.lower(), "bpm": args.bpm, "hook": hook["hook"], **meta,
            "languages": langs, "picture": pic["picture"], "variant": variant}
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

    import listen
    result["heard"] = listen.listen(data, out)  # warn-only

    # 6) cover (a failed or rejected cover falls back to the video frame, and result.json says so)
    cover_png = None
    try:
        cover_png = make_cover(cli, data, out)
    except BudgetExceeded:
        raise
    except Exception as e:
        result["cover_error"] = f"{type(e).__name__}: {str(e)[:200]}"

    # 7) AI judge on the contact sheet
    jschema = {"type": "object", "required": ["score", "blocking", "notes", "cover_score", "cover_defects"], "properties": {
        "cover_score": {"type": "number", "minimum": 0, "maximum": 100}, "cover_defects": {"type": "array", "items": {"type": "string"}},
        "score": {"type": "number", "minimum": 0, "maximum": 100},
        "blocking": {"type": "array", "items": {"type": "string"}}, "notes": {"type": "string"}}}
    # the judge's criteria, scale and threshold are unchanged; only the format description follows the variant
    what = ("It chants one English word in five languages on a beat; two cartoon characters trade the "
            "words; a card shows native script, a pronunciation guide and the language name." if variant != "guess3" else
            "It is a 'guess the language' quiz: one English word in three languages on a beat; it opens on the first "
            "native word with 'Guess the language?'; on each language card the name pill shows '?' (and the language "
            "codes at the bottom show '?') on purpose until the language name is said, then the name appears; two "
            "cartoon characters trade the words; a card shows native script, a pronunciation guide and the language name; "
            "it ends on the English word with 'How many did you get?' under it (a question for the comments), then loops.")
    judge = cli.json_step("judge", (
        "You judge a 9:16 YouTube Short from its 1-frame-per-second contact sheet (first image) and its frame 0 "
        f"(second image). {what} Word: '{data['word']}'. "
        f"Expected words: {json.dumps([(x['name'], x['native'], x['guide']) for x in data['languages']], ensure_ascii=False)}.\n"
        "Score 0-100 for professional quality and clarity for a scrolling viewer. blocking = list of defects that must "
        "stop release: letters touching a box or label, hands covering the picture, text overlapping art or other text, cropped or unreadable text, missing-glyph boxes, cut-off "
        "characters, a picture that does not show the word, wrong word, empty or broken frames. Empty list if none. "
        + ("The third image is the separate cover: score it 0-100 in cover_score and list its defects (overlapping, cropped, "
           "touching or hard-to-read text, wrong word, drawing not recognisable, broken layout) in cover_defects. "
           "The bottom fifth is empty on purpose (app buttons go there); do not list empty space or taste. "
           "List only defects that would stop you publishing it."
           if cover_png else "There is no cover image: cover_score 0, cover_defects empty.")),
        jschema, images=[out / "sheet.jpg", out / "frame0.png"] + ([cover_png] if cover_png else []), max_tokens=1500)
    ok = bool(cover_png) and judge["cover_score"] >= 75 and not judge["cover_defects"]
    result["cover"] = "model" if ok else "frame"
    result["judge"] = judge
    result["pass"] = bool(checks["pass"] and judge["score"] >= PASS_SCORE and not judge["blocking"])
    result["pass_score"] = PASS_SCORE
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--word", default="")
    ap.add_argument("--theme", default="anything")
    ap.add_argument("--id")
    ap.add_argument("--max-usd", type=float, default=0.60)
    ap.add_argument("--bpm", type=float, default=80)
    ap.add_argument("--variant", default="", help="classic | guess3 | ab (default: env CHANT_VARIANT, setting chant_variant, classic)")
    args = ap.parse_args()
    args.variant_chosen = choose_variant(args.variant)
    print(f"chant variant: {args.variant_chosen}", flush=True)
    args.id = wid = args.id or re.sub(r"[^a-z0-9]+", "-", (args.word or "auto").lower()).strip("-")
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
    if not res.get("pass") and res.get("word") and (res.get("checks_pass") is False or res.get("judge")):
        ff = HERE / "failed.json"   # a word that was made and still failed: never picked again
        failed = json.loads(ff.read_text()) if ff.exists() else []
        if res["word"].lower() not in failed:
            ff.write_text(json.dumps(failed + [res["word"].lower()]))
    if res.get("pass") and res.get("word"):   # remember the word, so the AI never picks it again
        uf = HERE / "used.json"
        used = json.loads(uf.read_text()) if uf.exists() else []
        if res["word"].lower() not in used:
            uf.write_text(json.dumps(used + [res["word"].lower()]))
        import suggest   # close the viewer's request when their word became a passing Short (not in test runs: dry_run)
        res["suggestion_marked"] = False if os.environ.get("LAB_RETRY_TEST") else suggest.mark_used("tentongues", res["word"])
        counts = json.loads(COUNTS.read_text()) if COUNTS.exists() else {}
        for c in res.get("languages", []):   # rotation memory: only Shorts that passed count
            counts[c] = counts.get(c, 0) + 1
        COUNTS.write_text(json.dumps(counts, indent=0, sort_keys=True))
    res["seconds"] = round(time.time() - t0, 1)
    (out / "result.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in res.items() if k != "trace"}, indent=1, ensure_ascii=False))
    sys.exit(0 if res.get("pass") else 1)


if __name__ == "__main__":
    main()
