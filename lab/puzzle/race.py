"""lab/puzzle/race.py: the cartoon RACE formats (owner 2026-12-23), the day after a puzzle day on Leo & Mia and Biscuit & Pepper.

Four wordless race scenes, one per month in turn (month index % 4), drawn in code like the puzzles (build.py):
  out   - "who gets out first?": four cast members, four traits, a day counter, a twist winner
  duel  - A vs B: two cast members climb to the same goal, a counter, one gets there
  stack - 1 vs 4: one big stack against four small ones, the big one breaks, the four together win
  life  - one character's life on three floors with AGE and TOTAL counters; each floor's jar fills per year lived
One free LunaRoute call (glm-5.3) writes the words (title, trait labels, tiny bubbles, twist, end question) as JSON;
code checks every field and builds the motion, so the winner and every number are known by construction. If the model
fails twice, a built-in episode is used, so a race day never dies on the writer.
"Your comment adds a player" (owner 2026-12-23): up to four safe commenter names stand as fans with name tags; the end
card says "COMMENT TO JOIN THE NEXT RACE". Names come from Supabase `comments` and fail open.

  spec(channel, rtype, seed, used, names, client) -> spec for build.build (scene race_<type>)
  python lab/puzzle/race.py <channel> <type> [seed]   # the built-in episode as a spec (no model, no names)
"""
from __future__ import annotations

import json
import os
import random
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
TYPES = ("out", "duel", "stack", "life")
STEP = "race_write"
CAST = {"leomia": ["leo", "mia", "dad", "mum", "waffles"], "pets": ["biscuit", "pepper", "sal", "zoe"]}
NAME = {"biscuit": "Biscuit", "waffles": "Waffles", "pepper": "Pepper", "sal": "Grandpa Sal", "zoe": "Zoe", "leo": "Leo",
        "mia": "Mia", "dad": "Dad", "mum": "Mum"}
WHAT = {"biscuit": "a golden dog", "waffles": "a brown family dog", "pepper": "a grey cat", "sal": "Grandpa Sal, an old man",
        "zoe": "Zoe, a girl", "leo": "Leo, a boy", "mia": "Mia, his little sister in a yellow beanie", "dad": "Dad", "mum": "Mum"}
SHOWS = {"leomia": "The Leo & Mia Show (a family cartoon)", "pets": "Biscuit & Pepper (a dog and a cat with Grandpa Sal and Zoe)"}
ITEMS = ("bone", "fish", "ball", "cookie", "star")
STYLES = ("rush", "loop", "steady", "late", "sleep")
WIN_STYLES = ("steady", "late", "sleep")
COUNTERS = ("DAY", "WEEK", "MONTH")
BGS = [["#2b2f5e", "#3c4a8a"], ["#3a2b5e", "#6a3c8a"], ["#1f4a5e", "#2f7a8a"], ["#4a2b3e", "#8a3c5a"]]
# what the screen shows at the two bubble moments of each style (the writer is told this so the words fit the picture)
MOMENT = {"rush": ("dashes off fast at the start", "gets stuck halfway and cannot move"),
          "loop": ("makes good progress", "keeps sliding back to the start"),
          "steady": ("takes one small step at a time", "is still going, slowly"),
          "late": ("does nothing for a long time", "suddenly speeds up near the end"),
          "sleep": ("sleeps the whole time", "a key falls on them and they wake up (winner) / still asleep (others)")}
BUBBLE_U = {"rush": (0.08, 0.42), "loop": (0.12, 0.5), "steady": (0.2, 0.6), "late": (0.22, 0.66), "sleep": (0.16, 0.7)}
BAD = re.compile(r"\b(war|army|soldier|gun|shoot|kill|dead|die|blood|bomb|fight|punch|hit|hate|stupid|dumb|idiot|ugly|fat|"
                 r"god|allah|jesus|church|mosque|pray|politic|president|vote|election|trump|biden|modi|khan|india|pakistan|"
                 r"israel|gaza|russia|ukraine|china|beer|wine|drunk|smoke|vape|drug|sexy|kiss|date|dating|money|cash|\$|rich|"
                 r"poor|dollar|rupee|bet|casino|crypto|bitcoin|diet|weight|skinny)\b", re.I)


def clean(s) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()


def words_ok(s: str, most: int) -> list[str]:
    s = clean(s)
    errs = []
    if not s:
        errs.append("empty text")
    if len(s) > most:
        errs.append(f"'{s}' is longer than {most} characters")
    if BAD.search(s):
        errs.append(f"'{s}' uses a word that is not allowed on a kids' cartoon")
    if re.search(r"[^\w\s!?.,'&:-]", s):
        errs.append(f"'{s}' has symbols or emoji (letters, digits and !?.,'&:- only)")
    return errs


# ------------------------------------------------------------------ built-in episodes (the writer's fallback)
FALLBACK = {
    "leomia": {
        "out": {"theme": "who gets out of the maze", "title": "WHO GETS OUT FIRST?", "counter": "DAY", "end": 40,
                "lanes": [{"who": "leo", "label": "SHOW-OFF", "style": "rush", "bubbles": ["Too easy!", "Wait, why?"]},
                          {"who": "mia", "label": "WORRIER", "style": "loop", "bubbles": ["Got it!", "Start again?"]},
                          {"who": "dad", "label": "NAP KING", "style": "sleep", "bubbles": ["Five more min", "Oh! A key!"]},
                          {"who": "waffles", "label": "SNIFFER", "style": "steady", "bubbles": ["Sniff sniff", "Still sniffing"]}],
                "winner": 2, "twist": "THE NAP KING WINS?!", "question": "WHICH ONE ARE YOU?",
                "yt_title": "Who gets out first? The answer is silly 😴", "description": "Four of the family, four ways to try. Guess who gets out first before day 40."},
        "duel": {"theme": "learning to ride a bike", "title": "WHO RIDES FIRST?", "counter": "DAY", "end": 30, "goal": "BIKE!",
                 "lanes": [{"who": "leo", "label": "WATCHES VIDEOS", "style": "loop", "bubbles": ["I know it all", "Back to video 1"]},
                           {"who": "mia", "label": "JUST TRIES", "style": "steady", "bubbles": ["Wobble wobble", "Again!"]}],
                 "winner": 1, "twist": "TRYING BEATS WATCHING!", "question": "WATCH OR TRY?",
                 "yt_title": "Watch videos or just try? Who rides first 🚲", "description": "Leo watches every video. Mia just gets on the bike. Who rides first?"},
        "stack": {"theme": "one big toy or four little hobbies", "title": "1 TOY VS 4 HOBBIES", "counter": "DAY", "end": 60, "item": "star",
                  "unit": "FUN", "left": {"who": "leo", "label": "ONE ROBOT", "bubbles": ["Best toy ever!", "It broke!"]},
                  "right": {"who": "mia", "labels": ["DRAW", "SING", "DANCE", "BUILD"], "bubbles": ["A bit of each", "Still fun!"]},
                  "break_text": "ROBOT BROKE!", "twist": "FOUR LITTLE ONES WIN!", "question": "ONE BIG OR FOUR SMALL?",
                  "yt_title": "One big toy or four little hobbies? ⭐", "description": "Leo has one amazing robot. Mia has four small hobbies. Count the stars after 60 days."},
        "life": {"theme": "reading ten minutes a day", "title": "10 MINUTES A DAY", "who": "leo", "habit": "READS", "unit": "BOOKS", "item": "star",
                 "floors": [{"from": 6, "to": 12, "per_year": 12, "bubble": "Just one page"}, {"from": 13, "to": 25, "per_year": 20, "bubble": "One more book"},
                            {"from": 26, "to": 60, "per_year": 24, "bubble": "Never stopped"}],
                 "twist": "1,184 BOOKS!", "question": "WHAT WOULD YOU START?",
                 "yt_title": "What 10 minutes a day turns into 📚", "description": "Leo reads ten minutes a day from age 6. Watch what it adds up to by 60."},
    },
    "pets": {
        "out": {"theme": "who gets out of the garden first", "title": "WHO GETS OUT FIRST?", "counter": "DAY", "end": 40,
                "lanes": [{"who": "biscuit", "label": "GREEDY", "style": "rush", "bubbles": ["Snacks first!", "Too full..."]},
                          {"who": "pepper", "label": "LAZY", "style": "sleep", "bubbles": ["Nap time", "Oh! A key!"]},
                          {"who": "sal", "label": "PATIENT", "style": "steady", "bubbles": ["Slow and easy", "Nearly..."]},
                          {"who": "zoe", "label": "BUSY", "style": "loop", "bubbles": ["On my way!", "Forgot my bag"]}],
                "winner": 1, "twist": "THE LAZY CAT WINS?!", "question": "WHO ARE YOU?",
                "yt_title": "Who gets out first? Not who you think 🐱", "description": "Four friends, four ways to try. Guess who gets out before day 40."},
        "duel": {"theme": "catching the red ball", "title": "WHO GETS THE BALL?", "counter": "DAY", "end": 20, "goal": "BALL!",
                 "lanes": [{"who": "biscuit", "label": "CHASES", "style": "rush", "bubbles": ["Zoom zoom!", "So tired..."]},
                           {"who": "pepper", "label": "WAITS", "style": "late", "bubbles": ["Not yet", "Now!"]}],
                 "winner": 1, "twist": "WAITING WINS!", "question": "CHASE OR WAIT?",
                 "yt_title": "Chase it or wait for it? 🐶 vs 🐱", "description": "Biscuit chases the ball all day. Pepper waits. Who gets it first?"},
        "stack": {"theme": "one bowl or four bowls", "title": "1 BOWL VS 4 BOWLS", "counter": "DAY", "end": 30, "item": "bone",
                  "unit": "BONES", "left": {"who": "biscuit", "label": "ONE BIG BOWL", "bubbles": ["All mine!", "Oh no!"]},
                  "right": {"who": "pepper", "labels": ["SOFA", "BED", "BOX", "GARDEN"], "bubbles": ["Hide a few", "Still got some"]},
                  "break_text": "BOWL TIPPED!", "twist": "FOUR SMALL BOWLS WIN!", "question": "ONE BIG OR FOUR SMALL?",
                  "yt_title": "One big bowl or four small ones? 🦴", "description": "Biscuit keeps every bone in one bowl. Pepper hides them in four places. Who has more after 30 days?"},
        "life": {"theme": "learning one trick a month", "title": "ONE TRICK A MONTH", "who": "biscuit", "habit": "LEARNS", "unit": "TRICKS", "item": "bone",
                 "floors": [{"from": 1, "to": 3, "per_year": 12, "bubble": "Sit! Easy"}, {"from": 4, "to": 8, "per_year": 12, "bubble": "Roll over!"},
                            {"from": 9, "to": 14, "per_year": 6, "bubble": "Still learning"}],
                 "twist": "132 TRICKS!", "question": "WHAT WOULD YOU LEARN?",
                 "yt_title": "One trick a month adds up to this 🐶", "description": "Biscuit learns one trick a month from his first birthday. Watch the jar fill up."},
    },
}


# ------------------------------------------------------------------ the writer (one free LunaRoute call)
def schema(rtype: str) -> dict:
    s = lambda: {"type": "string"}   # noqa: E731
    lane = {"type": "object", "required": ["who", "label", "style", "bubbles"],
            "properties": {"who": s(), "label": s(), "style": {"type": "string", "enum": list(STYLES)},
                           "bubbles": {"type": "array", "items": s()}}}
    base = {"theme": s(), "title": s(), "twist": s(), "question": s(), "yt_title": s(), "description": s()}
    if rtype in ("out", "duel"):
        props = {**base, "counter": {"type": "string", "enum": list(COUNTERS)}, "end": {"type": "integer"},
                 "lanes": {"type": "array", "items": lane}, "winner": {"type": "integer"}}
        if rtype == "duel":
            props["goal"] = s()
    elif rtype == "stack":
        side = lambda extra: {"type": "object", "required": ["who", *extra, "bubbles"], "properties": {   # noqa: E731
            "who": s(), "label": s(), "labels": {"type": "array", "items": s()}, "bubbles": {"type": "array", "items": s()}}}
        props = {**base, "counter": {"type": "string", "enum": list(COUNTERS)}, "end": {"type": "integer"},
                 "item": {"type": "string", "enum": list(ITEMS)}, "unit": s(), "left": side(["label"]), "right": side(["labels"]),
                 "break_text": s()}
    else:
        floor = {"type": "object", "required": ["from", "to", "per_year", "bubble"],
                 "properties": {"from": {"type": "integer"}, "to": {"type": "integer"}, "per_year": {"type": "integer"}, "bubble": s()}}
        props = {**base, "who": s(), "habit": s(), "unit": s(), "item": {"type": "string", "enum": list(ITEMS)},
                 "floors": {"type": "array", "items": floor}}
    return {"type": "object", "required": sorted(props), "properties": props}


def check(ep: dict, channel: str, rtype: str) -> list[str]:
    """every rule the scene needs; the model gets these back as repair notes"""
    errs: list[str] = []
    cast = CAST[channel]
    for k, most in (("title", 24), ("twist", 24), ("question", 24)):
        errs += [f"{k}: {e}" for e in words_ok(ep.get(k), most)]
    for k, most in (("yt_title", 70), ("description", 220)):
        if not clean(ep.get(k)) or len(clean(ep.get(k))) > most:
            errs.append(f"{k}: needed, at most {most} characters")
        elif BAD.search(clean(ep.get(k))):
            errs.append(f"{k}: uses a word that is not allowed on a kids' cartoon")
    if rtype in ("out", "duel", "stack") and not 10 <= int(ep.get("end") or 0) <= 100:
        errs.append("end: the counter must end between 10 and 100")
    if rtype in ("out", "duel"):
        lanes = ep.get("lanes") or []
        need = 4 if rtype == "out" else 2
        if len(lanes) != need:
            return errs + [f"lanes: exactly {need} needed"]
        whos = [ln.get("who") for ln in lanes]
        if any(w not in cast for w in whos) or len(set(whos)) != need:
            errs.append(f"lanes: who must be {need} different keys from {cast}")
        if len({clean(ln.get('label')).upper() for ln in lanes}) != need:
            errs.append("lanes: every label must be different")
        for i, ln in enumerate(lanes):
            errs += [f"lane {i} label: {e}" for e in words_ok(ln.get("label"), 14 if rtype == "out" else 16)]
            b = ln.get("bubbles") or []
            if len(b) != 2:
                errs.append(f"lane {i}: exactly 2 bubbles")
            errs += [f"lane {i} bubble: {e}" for x in b for e in words_ok(x, 20)]
            if ln.get("style") not in STYLES:
                errs.append(f"lane {i}: style must be one of {STYLES}")
        w = ep.get("winner")
        if not isinstance(w, int) or not 0 <= w < need:
            errs.append(f"winner: an index 0..{need - 1}")
        elif lanes[w].get("style") not in WIN_STYLES:
            errs.append(f"winner: the winner's style must be one of {WIN_STYLES} (the twist)")
        elif sum(ln.get("style") in WIN_STYLES for ln in lanes) > (2 if rtype == "out" else 2):
            errs.append("lanes: at most two lanes may use steady/late/sleep, the others rush or loop")
        if rtype == "duel":
            errs += [f"goal: {e}" for e in words_ok(ep.get("goal"), 18)]
    elif rtype == "stack":
        L, R = ep.get("left") or {}, ep.get("right") or {}
        if L.get("who") not in cast or R.get("who") not in cast or L.get("who") == R.get("who"):
            errs.append(f"left.who and right.who: two different keys from {cast}")
        errs += [f"left label: {e}" for e in words_ok(L.get("label"), 14)]
        labs = R.get("labels") or []
        if len(labs) != 4 or len({clean(x).upper() for x in labs}) != 4:
            errs.append("right.labels: exactly 4 different labels")
        errs += [f"right label: {e}" for x in labs for e in words_ok(x, 7)]
        for side in (L, R):
            if len(side.get("bubbles") or []) != 2:
                errs.append("each side: exactly 2 bubbles")
            errs += [f"bubble: {e}" for x in side.get("bubbles") or [] for e in words_ok(x, 20)]
        errs += [f"unit: {e}" for e in words_ok(ep.get("unit"), 8)]
        errs += [f"break_text: {e}" for e in words_ok(ep.get("break_text"), 16)]
        if ep.get("item") not in ITEMS:
            errs.append(f"item: one of {ITEMS}")
    else:
        if ep.get("who") not in cast:
            errs.append(f"who: one key from {cast}")
        errs += [f"habit: {e}" for e in words_ok(ep.get("habit"), 12)] + [f"unit: {e}" for e in words_ok(ep.get("unit"), 8)]
        fl = ep.get("floors") or []
        if len(fl) != 3:
            return errs + ["floors: exactly 3"]
        pet = ep.get("who") in ("biscuit", "pepper", "waffles")
        lo, hi = (1, 16) if pet else (4, 80)
        prev = None
        for i, f in enumerate(fl):
            a, b, r = int(f.get("from") or 0), int(f.get("to") or 0), int(f.get("per_year") or 0)
            if not (lo <= a < b <= hi):
                errs.append(f"floor {i}: ages {lo}..{hi}, from < to")
            if prev is not None and a != prev + 1:
                errs.append(f"floor {i}: must start the year after floor {i - 1} ends")
            if not 1 <= r <= 400:
                errs.append(f"floor {i}: per_year 1..400")
            errs += [f"floor {i} bubble: {e}" for e in words_ok(f.get("bubble"), 20)]
            prev = b
        if ep.get("item") not in ITEMS:
            errs.append(f"item: one of {ITEMS}")
        if not errs:
            total = life_total(ep)
            num = re.sub(r"[^\d]", "", clean(ep.get("twist")))
            if not num or int(num) != total:
                errs.append(f"twist: must show the real total in digits, {total:,} (no number words)")
    return errs


def prompt(channel: str, rtype: str, used: list[str], month_theme: str | None) -> str:
    cast = "\n".join(f"  {k}: {WHAT[k]}" for k in CAST[channel])
    kind = {
        "out": ("WHO GETS OUT FIRST: four lanes, one cast member each, every lane labelled with a trait (SHOW-OFF, LAZY, "
                "PATIENT...). A counter runs from 1 to `end`. Each lane moves the way its style says. The winner is a surprise "
                "twist (for example the lazy one wins because a key falls on them), but it must teach something small and kind."),
        "duel": ("A VS B: two cast members race to the same goal (written at the top of the screen), each with a trait label "
                 "(PLANS IT ALL vs JUST STARTS). A counter runs from 1 to `end`. One gets there first."),
        "stack": ("1 VS 4: the left character keeps everything in ONE big stack (left.label); the right one spreads it over FOUR small "
                  "stacks (right.labels, one short word each). The counter runs from 1 to `end`. The big stack grows fast, then "
                  "breaks (break_text), and the four small ones together win. `item` is what is stacked, `unit` what it counts."),
        "life": ("A LIFE ON THREE FLOORS: one character, three stages of life on three floors of a house, an age counter. Each "
                 "floor has its own jar that gets `per_year` of something good (`unit`, a small habit) each year of that stage; a TOTAL "
                 "counter adds all three jars. `twist` must contain the final total in digits (the sum of per_year x years of each "
                 "floor), for example \"1,184 BOOKS!\"."),
    }[rtype]
    styles = "\n".join(f"  {k}: bubble 1 when it {a}; bubble 2 when it {b}" for k, (a, b) in MOMENT.items())
    avoid = "; ".join(used[-30:]) or "none yet"
    theme = f"\nThis month's series theme: {month_theme}. Keep this episode inside it but new." if month_theme else ""
    return f"""You write one episode of a daily WORDLESS cartoon race Short for the YouTube channel {SHOWS[channel]}.
Viewers are families and kids. Nothing is spoken; the only words on screen are short labels, tiny speech bubbles,
a title, a twist line and an end question. Funny, warm, a small life lesson, never mean.

Format: {kind}
Cast (use these keys only):
{cast}
Styles for race lanes (rush and loop never win; the winner is steady, late or sleep):
{styles}

Rules:
- Title, twist and question: at most 24 characters each, CAPITAL LETTERS, no emoji. The question asks the viewer to pick
  a side or say which one they are (it ends the video).
- Labels: one or two words. Goal (duel only): one to three words, at most 18 characters. Bubbles: two to four words, at most 20 characters including spaces, plain letters (no emoji, no symbols).
- yt_title: the YouTube title, up to 70 characters, may end with one emoji. description: one or two plain sentences.
- Never: war, fighting, weapons, politics, religion, money or prices, food diets, body shape, real people or brands.
- Do not repeat these earlier themes: {avoid}{theme}
Write `theme` as a short plain phrase (it is remembered so it is not used again)."""


def write(client, channel: str, rtype: str, used: list[str], month_theme: str | None = None) -> dict:
    os.environ.setdefault(f"LAB_STEP_{STEP.upper()}", "lunaroute:glm-5.3")
    nt = os.environ.get("LAB_NO_THINKING", "")
    if STEP not in nt.split(","):
        os.environ["LAB_NO_THINKING"] = ",".join(x for x in (nt, STEP) if x)
    ep = client.json_step(STEP, prompt(channel, rtype, used, month_theme), schema(rtype), max_tokens=3000,
                          check=lambda o: check(o, channel, rtype))
    return ep


# ------------------------------------------------------------------ commenters as fans (fail open)
SAFE_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9._]{2,15}$")
NO_NAME = re.compile(r"(fuck|shit|sex|porn|nazi|hitler|kill|dead|hate|ass|dick|cock|pussy|bitch|nigg|fag|retard|slut|whore|"
                     r"http|www|\.com|bot|official|admin|youtube|tiktok|insta|crypto|onlyfans|free|win|army|war|modi|trump|biden|"
                     r"khan|allah|jesus|god|leo|mia|biscuit|pepper|show|faceless|plainsight)", re.I)


def safe_name(a: str) -> str | None:
    a = clean(a).lstrip("@").replace(" ", "")
    if not SAFE_NAME.match(a) or NO_NAME.search(a) or sum(c.isdigit() for c in a) > 4:
        return None
    return a


def commenters(channel: str, n: int = 4, timeout: float = 8.0) -> list[str]:
    """up to n viewer names from the channel's recent comments (newest first), never ours, never a flagged comment"""
    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_SERVICE_KEY")
    if not url or not key or os.environ.get("RACE_NAMES") == "0":
        return []
    try:
        q = urllib.parse.urlencode({"select": "author,flagged,flag_reason,platform_comment_id,publications!inner(content_id)",
                                    "publications.content_id": f"like.{channel}-*", "order": "posted_at.desc.nullslast", "limit": "200"})
        req = urllib.request.Request(f"{url.rstrip('/')}/rest/v1/comments?{q}", headers={"apikey": key, "Authorization": f"Bearer {key}"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            rows = json.loads(r.read())
    except Exception as e:  # noqa: BLE001 - fail open: no names, the race still runs
        print(f"race: commenter names skipped ({type(e).__name__})", flush=True)
        return []
    out: list[str] = []
    for row in rows:
        if row.get("flagged") or row.get("flag_reason") or "." in str(row.get("platform_comment_id") or ""):
            continue   # flagged, roasted, or one of the reply rows (ours live there too)
        nm = safe_name(row.get("author") or "")
        if nm and nm.lower() not in {x.lower() for x in out}:
            out.append(nm)
        if len(out) >= n:
            break
    return out


# ------------------------------------------------------------------ motion (code decides every number)
T0 = 1.0
RUN = {"out": 29.0, "duel": 26.0, "stack": 27.0, "life": 28.0}
FIN, END = 3.4, 5.2
UW = 0.86   # the winner arrives here (share of the run)


def curve(style: str, win: bool, rng: random.Random) -> tuple[list, list]:
    """(points [[u, p]], events [[u, kind]]) for one lane; p = 0..1 of the way, 1 = out"""
    j = lambda a: round(a + rng.uniform(-.02, .02), 3)   # noqa: E731
    if style == "rush":
        top = j(.58)
        return [[0, 0], [.2, top], [.26, top], [1, top + .02]], [[.27, "stuck"]]
    if style == "loop":
        pts, ev, u = [[0, 0]], [], 0.0
        for k in range(3):
            hi = j(.34 + .07 * k)
            pts += [[round(u + .17, 3), hi], [round(u + .21, 3), j(.06)]]
            ev.append([round(u + .19, 3), "back"])
            u += .27
        pts.append([1, j(.3)])
        return pts, ev
    if style == "steady":
        end = 1.0 if win else j(.74)
        pts = [[0, 0]]
        for k in range(1, 10):   # one small step, a short wait, the next step
            u = k / 9 * (UW if win else 1)
            pts += [[round(u - .045, 3), round(end * (k - 1) / 9, 3)], [round(u, 3), round(end * k / 9, 3)]]
        return pts + ([[1, 1]] if win else []), []
    if style == "late":
        return ([[0, 0], [.55, .05], [UW, 1], [1, 1]] if win else [[0, 0], [.6, .05], [.95, j(.66)], [1, j(.66)]]), [[.55 if win else .6, "go"]]
    # sleep
    if win:
        return [[0, 0], [.64, 0], [UW, 1], [1, 1]], [[.6, "key"], [.64, "wake"]]
    return [[0, 0], [1, 0]], []


def at_u(pts: list, u: float) -> float:
    for (u0, p0), (u1, p1) in zip(pts, pts[1:]):
        if u <= u1:
            return p0 + (p1 - p0) * max(0.0, min(1.0, (u - u0) / ((u1 - u0) or 1)))
    return pts[-1][1]


def race_lanes(ep: dict, rng: random.Random) -> tuple[list, list[int]]:
    lanes = []
    for i, ln in enumerate(ep["lanes"]):
        pts, ev = curve(ln["style"], i == ep["winner"], rng)
        ub = BUBBLE_U[ln["style"]]
        lanes.append({"who": ln["who"], "label": clean(ln["label"]).upper(), "style": ln["style"], "pts": pts, "ev": ev,
                      "bub": [[ub[0] + .02 * i, clean(ln["bubbles"][0])], [ub[1] + .02 * i, clean(ln["bubbles"][1])]]})
    # final order: the winner, then the furthest along; ties are broken by nudging the later lane back a little
    fin = [at_u(ln["pts"], 1.0) for ln in lanes]
    order = sorted(range(len(lanes)), key=lambda i: (i != ep["winner"], -fin[i], i))
    for a, b in zip(order[1:], order[2:]):
        if abs(fin[a] - fin[b]) < .05:
            lanes[b]["pts"][-1][1] = round(fin[a] - .06, 3)
            fin[b] = fin[a] - .06
    return lanes, order


def bubbles_spread(lanes: list, run: float) -> None:
    """no two bubbles start within 1.1 s of each other (one thing to read at a time)"""
    allb = sorted((b[0], i, k) for i, ln in enumerate(lanes) for k, b in enumerate(ln["bub"]))
    last = -9.0
    for u, i, k in allb:
        u2 = max(u, last + 1.1 / run)
        lanes[i]["bub"][k][0] = round(min(u2, .9), 3)
        last = u2


def stack_model(ep: dict, rng: random.Random) -> dict:
    ub = round(rng.uniform(.42, .52), 3)
    peak = rng.randint(26, 32)
    after = rng.randint(3, 5)
    rates = [rng.randint(8, 12) for _ in range(4)]
    while sum(rates) <= peak:
        rates[rates.index(min(rates))] += 1
    return {"break": ub, "peak": peak, "after": after, "rates": rates, "left_end": after, "right_end": sum(rates)}


def life_total(ep: dict) -> int:
    return sum(int(f["per_year"]) * (int(f["to"]) - int(f["from"]) + 1) for f in ep["floors"])


def build_spec(channel: str, rtype: str, ep: dict, seed: str, names: list[str]) -> dict:
    rng = random.Random(f"race:{channel}:{rtype}:{seed}")
    run = RUN[rtype]
    T1 = T0 + run
    P = {"type": rtype, "title": clean(ep["title"]).upper(), "twist": clean(ep["twist"]).upper(), "question": clean(ep["question"]).upper(),
         "names": names[:4], "T0": T0, "T1": T1, "TF": T1 + FIN, "TE": T1 + FIN + END, "bg": rng.choice(BGS), "seed": rng.randint(1, 999)}
    ans: dict = {}
    if rtype in ("out", "duel"):
        lanes, order = race_lanes(ep, rng)
        bubbles_spread(lanes, run)
        P.update(counter=ep["counter"], c0=1, c1=int(ep["end"]), lanes=lanes, winner=ep["winner"], order=order,
                 goal=clean(ep.get("goal")).upper())
        ans = {"winner": lanes[ep["winner"]]["who"], "order": [lanes[i]["who"] for i in order]}
        stops = [T0 + UW * run]
    elif rtype == "stack":
        m = stack_model(ep, rng)
        L, R = ep["left"], ep["right"]
        P.update(counter=ep["counter"], c0=1, c1=int(ep["end"]), item=ep["item"], unit=clean(ep["unit"]).upper(), model=m,
                 left={"who": L["who"], "label": clean(L["label"]).upper(), "bub": [[.12, clean(L["bubbles"][0])], [m["break"] + .03, clean(L["bubbles"][1])]]},
                 right={"who": R["who"], "labels": [clean(x).upper() for x in R["labels"]], "bub": [[.26, clean(R["bubbles"][0])], [.72, clean(R["bubbles"][1])]]},
                 breaktext=clean(ep["break_text"]).upper())
        ans = {"left": m["left_end"], "right": m["right_end"], "peak": m["peak"], "winner": "right"}
        stops = [T0 + m["break"] * run]
    else:
        fl = [{"from": int(f["from"]), "to": int(f["to"]), "per": int(f["per_year"]), "bub": clean(f["bubble"])} for f in ep["floors"]]
        tot = 0
        for f in fl:
            f["start"] = tot
            tot += f["per"] * (f["to"] - f["from"] + 1)
            f["end"] = tot
        P.update(counter="AGE", c0=fl[0]["from"], c1=fl[-1]["to"], who=ep["who"], habit=clean(ep["habit"]).upper(), unit=clean(ep["unit"]).upper(),
                 item=ep["item"], floors=fl, total=tot)
        ans = {"total": tot}
        stops = [T1 - .2]
    return {"scene": f"race_{rtype}", "P": P, "voice": "af_heart", "say": [], "music": {"series": channel, "stops": stops},
            "title": clean(ep["yt_title"]), "description": clean(ep["description"]),
            "hashtags": ["#cartoon", "#whowins", "#race"], "answer": ans, "episode": ep, "rtype": rtype,
            "signature": f"{rtype}:{re.sub(r'[^a-z0-9]+', '-', clean(ep['theme']).lower()).strip('-')[:60]}"}


def spec(channel: str, rtype: str, seed: str, used: list[str], names: list[str], client=None, month_theme: str | None = None) -> dict:
    """the model writes the words when a client is given; a failed or missing writer falls back to the built-in episode"""
    ep, src = None, "builtin"
    if client is not None:
        try:
            ep, src = write(client, channel, rtype, used, month_theme), "model"
        except Exception as e:  # noqa: BLE001 - a writer failure must not cost the day
            print(f"race writer failed ({type(e).__name__}: {str(e)[:200]}); using the built-in episode", flush=True)
    if ep is not None:
        try:
            sp = build_spec(channel, rtype, ep, seed, names)
            sp["writer"] = src
            return sp
        except Exception as e:  # noqa: BLE001 - a reply that passed the checks but cannot be drawn: built-in instead
            print(f"race episode could not be built ({type(e).__name__}: {str(e)[:200]}); using the built-in episode", flush=True)
    ep = json.loads(json.dumps(FALLBACK[channel][rtype]))
    errs = check(ep, channel, rtype)
    if errs:
        raise RuntimeError(f"built-in {channel}/{rtype} episode is broken: {errs}")
    sp = build_spec(channel, rtype, ep, seed, names)
    sp["writer"] = "builtin"
    return sp


def describe(sp: dict) -> str:
    P, a = sp["P"], sp["answer"]
    if sp["rtype"] in ("out", "duel"):
        lanes = "; ".join(f"{ln['label']} ({ln['who']}, {MOMENT[ln['style']][0]}, then {MOMENT[ln['style']][1].split(' (')[0]})" for ln in P["lanes"])
        kind = "four lanes, who gets out of the door first" if sp["rtype"] == "out" else f"two climbers racing up to {P['goal']}"
        return (f"A wordless cartoon race: {kind}. A {P['counter']} counter runs 1 to {P['c1']}. Lanes: {lanes}. "
                f"Winner: {P['lanes'][P['winner']]['label']} ({a['winner']}); the twist line '{P['twist']}' shows when they win, then place "
                f"badges 1ST..., then an end card asking '{P['question']}' and 'COMMENT TO JOIN THE NEXT RACE'.")
    if sp["rtype"] == "stack":
        m = P["model"]
        return (f"A wordless cartoon race, 1 vs 4: {P['left']['label']} ({P['left']['who']}) keeps {P['unit'].lower()} in one big tube; "
                f"{P['right']['who']} spreads them over four small tubes ({', '.join(P['right']['labels'])}). The big tube climbs to {m['peak']}, "
                f"then breaks ('{P['breaktext']}') and ends at {a['left']}; the four small ones end at {a['right']} together. "
                f"Twist line '{P['twist']}', then the end card '{P['question']}' and 'COMMENT TO JOIN THE NEXT RACE'.")
    fl = "; ".join(f"floor {i + 1}: ages {f['from']}-{f['to']}, +{f['per']} a year, jar 0 -> {f['end'] - f['start']}, TOTAL {f['start']} -> {f['end']}" for i, f in enumerate(P["floors"]))
    return (f"A wordless cartoon life timeline: {P['who']} on three floors of a house, an AGE counter from {P['c0']} to {P['c1']}. "
            f"Habit: {P['habit']} {P['unit'].lower()}. Each floor's jar shows +per a year times the years lived on that floor (jar = per x (age - first age + 1)); the TOTAL counter adds the three jars. {fl}. "
            f"Final total {a['total']:,} ('{P['twist']}'), then the end card '{P['question']}' and 'COMMENT TO JOIN THE NEXT RACE'.")


def summary(sp: dict) -> str:
    """the saved 'script' of a race (no ANSWER: line: nothing to reveal the next day)"""
    return "RACE: " + describe(sp)


if __name__ == "__main__":
    ch, rt = sys.argv[1], sys.argv[2]
    print(json.dumps(spec(ch, rt, sys.argv[3] if len(sys.argv) > 3 else "x", [], []), indent=1, ensure_ascii=False))
