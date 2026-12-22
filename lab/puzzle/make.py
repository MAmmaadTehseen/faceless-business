"""lab/puzzle/make.py: one puzzle spec for a cartoon channel, from a seed. No model calls: the answer is known by
construction, so a puzzle cannot carry a wrong fact.

  spec(channel, fmt, seed) -> {"scene", "P", "voice", "say", "title", "description", "hashtags", "answer", "signature"}
  fmt: "cups" (follow the item + things change in the room) | "odd" (find the odd one out, three levels) |
       "spot" (spot the difference, two levels) | "lines" (tangled lines: who gets the bone) |
       "shadow" (find the real shadow) | "count" (how many bones, how many dogs)
Timings here mirror the scene files (REVEAL, rounds); daily.py checks the voice cues against the times the scene reports.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

# owner 2026-12-22: "we need variations not always the cup one": six formats, rotated so none repeats within six days
FORMATS = ("cups", "spot", "lines", "odd", "shadow", "count")
SHOW = {
    "pets": {"dealers": [("biscuit", "pepper"), ("pepper", "biscuit"), ("sal", "biscuit"), ("biscuit", "sal"), ("pepper", "sal")],
             "items": ["bone", "fish", "ball", "cookie"], "odd": ["biscuit", "pepper", "sal", "zoe"], "voice": "am_puck"},
    "leomia": {"dealers": [("leo", "mia"), ("mia", "leo"), ("dad", "leo"), ("leo", "dad"), ("mia", "waffles"), ("waffles", "mia")],
               "items": ["star", "cookie", "ball", "bone"], "odd": ["leo", "mia", "dad", "waffles", "mum"], "voice": "af_heart"},
}
KIND = {"biscuit": "dog", "waffles": "dog", "pepper": "cat", "sal": "person", "zoe": "person", "leo": "person", "mia": "person", "dad": "person", "mum": "person"}
NAME = {"biscuit": "Biscuit", "waffles": "Waffles", "pepper": "Pepper", "sal": "Grandpa Sal", "zoe": "Zoe", "leo": "Leo", "mia": "Mia", "dad": "Dad", "mum": "Mum"}
HAS = {"sal": {"hair", "glasses", "tache"}, "zoe": {"hair"}, "leo": {"hair"}, "mia": {"beanie"}, "dad": {"hair", "glasses", "tache"}, "mum": {"hair"}}
# what the odd one has, by level; each must be visible at phone size in the grid
DIFFS = {
    "dog": {1: ["spot", "tongue", "ear"], 2: ["wink", "eyes", "ear"], 3: ["nose", "wink"]},
    "cat": {1: ["eyes", "ear"], 2: ["wink", "stripes"], 3: ["nose", "whiskers"]},
    "person": {1: ["hair", "glasses", "beanie"], 2: ["wink", "glasses", "pompom", "tache"], 3: ["brows", "wink"]},
}
SAY_DIFF = {"spot": "a dark patch round one eye", "tongue": "the tongue out", "ear": "one ear the other way", "wink": "one eye shut",
            "eyes": "blue eyes", "nose": "a different nose colour", "stripes": "no stripes on the head", "whiskers": "whiskers missing on one side",
            "hair": "red hair", "glasses": "glasses changed", "beanie": "a green beanie", "pompom": "no pompom", "tache": "a black moustache",
            "brows": "cross eyebrows"}
CHANGES = {"paint": "the painting", "lamp": "the lamp colour", "wall": "the wall colour", "plant": "the plant", "window": "day turns to night",
           "clock": "the clock time", "table": "the table colour"}
PAINTS = [("fish", "paw"), ("sun", "heart"), ("boat", "tree"), ("heart", "sun"), ("tree", "boat")]
WALLS = [("#7a4fd0", "#1f8f8a"), ("#d0604f", "#4f6fd0"), ("#2f8fd0", "#8f4fd0"), ("#e0973a", "#3aa86a")]
LAMPS = [("#ff5a5a", "#4aa8ff"), ("#ffd23f", "#5fcf6b"), ("#4aa8ff", "#ff8a3d")]
BGS = [["#5b3fc4", "#1f8f8a", "#c44f3f"], ["#2f6fd0", "#c4457a", "#2f9e62"], ["#d0763a", "#5b3fc4", "#1f7a9e"]]
T0, T1 = 1.75, 13.1


def fits(who: str, d: str) -> bool:
    """a person's difference must exist on that person and show at grid size (Dad's dark moustache cannot turn black)"""
    if KIND[who] != "person":
        return True
    has = HAS.get(who, set())
    if d in ("beanie", "pompom"):
        return who == "mia"
    if d == "hair":
        return "hair" in has
    if d == "tache":
        return who == "sal"
    return True


def final_slot(n: int, start: int, swaps: list) -> int:
    at = list(range(n))
    for a, b in swaps:
        at[a], at[b] = at[b], at[a]
    return at.index(start)


def cups(channel: str, rng: random.Random) -> dict:
    sh = SHOW[channel]
    n = rng.choice([4, 5, 5])
    swaps, last = [], None
    while len(swaps) < 21:
        a = rng.randrange(n)
        b = a + rng.choice([-1, 1]) if rng.random() < 0.6 else rng.randrange(n)
        if b == a or not 0 <= b < n or {a, b} == last:
            continue
        swaps.append([a, b])
        last = {a, b}
    start = rng.randrange(n)
    keys = rng.sample(list(CHANGES), 5)
    # six moments 1.15-1.5 s apart inside the fast shuffle; the dealer swap takes one of the middle ones
    t, times = rng.uniform(3.0, 3.4), []
    for _ in range(6):
        times.append(round(t, 2))
        t += rng.uniform(1.15, 1.5)
    order = rng.sample(keys, 5)
    order.insert(rng.randint(1, 4), "dealer")
    changes = {}
    for k, t in zip(order, times):
        span = 1.3 if k in ("dealer", "window", "lamp") else (6.2 if k in ("wall", "table") else 0.6)
        changes[k] = [t, round(min(T1 - 0.6, t + span), 2)]
    dealer = list(rng.choice(sh["dealers"]))
    item = rng.choice(sh["items"])
    P = {"n": n, "item": item, "start": start, "swaps": swaps, "T1": T1, "changes": changes, "dealer": dealer,
         "paint": list(rng.choice(PAINTS)), "wall": list(rng.choice(WALLS)), "lamp": list(rng.choice(LAMPS))}
    fin = final_slot(n, start, swaps) + 1
    nch = len(changes)
    TA, TR, TZ, TE = T1 + .1, T1 + 1.75, T1 + 2.85, T1 + 4.85
    nums = {4: "four", 5: "five", 6: "six", 7: "seven"}
    say = [{"id": "hook", "text": f"Keep your eyes on the {item}.", "at": 0.1, "speed": 1.12},
           {"id": "which", "text": "Which cup?", "at": TA + 0.05},
           {"id": "easy", "text": f"Cup {fin}. Easy, right?", "at": TR - 0.05, "speed": 1.12},
           {"id": "dealer", "text": f"Wait. The dealer was {NAME[dealer[0]]}.", "at": TZ + 0.3, "speed": 1.1},
           {"id": "find", "text": f"{nums[nch].capitalize()} things changed. Find the other {nums[nch - 1]}.", "at": TE, "speed": 1.1}]
    title = rng.choice([f"Keep your eyes on the {item} 👀", f"Can you follow the {item}? 👀", f"Which cup has the {item}? 👀"])
    ch_list = [CHANGES[k] for k in keys] + [f"the dealer ({NAME[dealer[0]]} became {NAME[dealer[1]]})"]
    return {"scene": "cups", "P": P, "voice": sh["voice"], "say": say, "title": title,
            "description": f"Follow the {item} under the cups. Then watch it again: {nch} things change while you are looking at the cups. How many did you catch?",
            "hashtags": ["#puzzle", "#brainteaser", "#cartoon"],
            "answer": {"cup": fin, "changes": ch_list},
            "signature": f"cups:{item}:{dealer[0]}>{dealer[1]}:{','.join(sorted(keys))}"}


def odd(channel: str, rng: random.Random) -> dict:
    sh = SHOW[channel]
    whos = rng.sample(sh["odd"], 3)
    layout = [(4, 5, 6.0), (5, 6, 6.0), (5, 7, 7.0)]
    rounds, ans = [], []
    for lvl, (who, (cols, rows, secs)) in enumerate(zip(whos, layout), 1):
        kind = KIND[who]
        pool = [d for d in DIFFS[kind][lvl] if fits(who, d)]
        diff = rng.choice(pool)
        idx = rng.randrange(cols * rows)
        rounds.append({"who": who, "cols": cols, "rows": rows, "odd": idx, "diff": diff, "secs": secs})
        said = SAY_DIFF[diff] if diff != "glasses" else ("no glasses" if "glasses" in HAS.get(who, set()) else "glasses on")
        ans.append({"level": lvl, "who": NAME[who], "row": idx // cols + 1, "column": idx % cols + 1, "difference": said})
    P = {"rounds": rounds, "bg": rng.choice(BGS)}
    t2 = 6.0 + 1.35
    say = [{"id": "hook", "text": "Find the odd one out!", "at": 0.1, "speed": 1.12},
           {"id": "l2", "text": "Level two.", "at": t2 + 0.15},
           {"id": "l3", "text": "Level three. The hard one.", "at": 2 * t2 + 0.15, "speed": 1.1},
           {"id": "end", "text": "How many did you get?", "at": 2 * t2 + 7.0 + 1.35 + 0.15, "speed": 1.08}]
    title = rng.choice(["Find the odd one out 🔍", f"Only one {NAME[whos[0]]} is different 🔍", "Spot the odd one out 🔍"])
    return {"scene": "odd", "P": P, "voice": sh["voice"], "say": say, "title": title,
            "description": "Three levels, one odd one out in each. How many did you find before the timer ran out?",
            "hashtags": ["#puzzle", "#spotthedifference", "#cartoon"], "answer": {"levels": ans},
            "signature": "odd:" + ",".join(f"{r['who']}/{r['diff']}" for r in rounds)}


ALL_ITEMS = ["bone", "fish", "ball", "cookie", "star"]
PLURAL = {"bone": "BONES", "fish": "FISH", "ball": "BALLS", "cookie": "COOKIES", "star": "STARS"}
NUM = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}
FACE = {"dog": ["spot", "tongue", "ear", "eyes", "wink"], "cat": ["eyes", "ear", "stripes", "wink"],
        "person": ["hair", "glasses", "beanie", "tache", "wink"]}
OUTLINE = {"dog": ["ear", "earL", "tuft"], "cat": ["ear", "earL", "bigears"]}
STYLE_DIFF = {"leo": "flat", "zoe": "nopony", "mum": "nobun", "sal": "spiky", "dad": "spiky", "mia": "pompom"}   # outline changes only: short hair sits inside the head shape
SAY_SHADOW = {"ear": "the right ear sticks up", "earL": "the left ear sticks up", "tuft": "a tuft of hair on top", "bigears": "the ears are too tall",
              "ears": "ears sticking out", "hat": "a party hat", "flat": "flat hair instead of spikes", "nopony": "no ponytail",
              "nobun": "no hair bun", "bald": "no hair", "spiky": "spiky hair", "pompom": "no pompom"}
COLLARS = ["#e8445a", "#2f9e62", "#ffd23f", "#8f4fd0", "#ff8a3d"]
SPOT_WALLS = ["#f2c14e", "#9fd3c7", "#f4a9a8", "#b8c4f2", "#c8e6a0"]


def cast_of(channel: str) -> list[str]:
    return SHOW[channel]["odd"]


def face_diff(who: str, rng: random.Random) -> str:
    return rng.choice([d for d in FACE[KIND[who]] if fits(who, d)])


def spot(channel: str, rng: random.Random) -> dict:
    whos = rng.sample(cast_of(channel), 2)
    rounds, ans = [], []
    for who, n, secs in zip(whos, (3, 5), (9.0, 13.0)):
        keys = ["moon", "clock", "lamp", "paint", "plant", "item", "mug", "books", "collar"]
        # the face and collar circles would overlap on the character: never both in one level
        diffs = rng.sample([k for k in keys if k != "collar"], n - 1) + ["face"] if n >= 5 else rng.sample(keys, n)
        rng.shuffle(diffs)
        it = rng.sample(ALL_ITEMS, 2)
        c0 = {"biscuit": "#3F7FE0", "waffles": "#E0453A"}.get(who)
        look = {"wall": rng.choice(SPOT_WALLS), "lamp": list(rng.choice(LAMPS)), "paint": list(rng.choice(PAINTS)), "item": it,
                "collar": rng.choice([c for c in COLLARS if c != c0])}
        face = face_diff(who, rng)
        rounds.append({"who": who, "diffs": diffs, "face": face, "secs": secs, "look": look})
        say = {"moon": "the window turns from day to night", "clock": "the clock time", "lamp": "the lamp colour", "paint": "the painting",
               "plant": "the plant is gone", "item": f"the {it[0]} on the table became a {it[1]}", "mug": "the mug is gone",
               "books": "one book is gone", "face": f"{NAME[who]}: {SAY_DIFF[face] if face != 'glasses' else ('no glasses' if 'glasses' in HAS.get(who, set()) else 'glasses on')}",
               "collar": (f"{NAME[who]}'s shirt colour" if KIND[who] == "person" else ("a collar appears" if who == "pepper" else f"{NAME[who]}'s collar colour"))}
        ans.append({"level": len(ans) + 1, "who": NAME[who], "changes": [say[d] for d in diffs]})
    t2a = 9.0 + 2.4
    tend = t2a + 13.0 + 2.4
    say = [{"id": "hook", "text": "Can you spot three differences?", "at": 0.1, "speed": 1.12},
           {"id": "l2", "text": "Now five. Go!", "at": t2a + 0.15, "speed": 1.08},
           {"id": "hurry", "text": "Five seconds!", "at": t2a + 13.0 - 4.95, "speed": 1.1},   # the timer reads 5 when it starts
           {"id": "end", "text": "How many did you find?", "at": tend + 0.15, "speed": 1.08}]
    title = rng.choice(["Spot the difference 👀", "Can you spot all 8 differences? 👀", f"Spot the difference with {NAME[whos[0]]} 👀"])
    return {"scene": "spot", "P": {"rounds": rounds, "bg": rng.choice(BGS)}, "voice": SHOW[channel]["voice"], "say": say, "title": title,
            "description": "Two pictures, a few changes. Three to find in level one, five in level two. How many did you get before the timer ran out?",
            "hashtags": ["#spotthedifference", "#puzzle", "#cartoon"], "answer": {"levels": ans},
            "signature": "spot:" + ",".join(f"{r['who']}/{'+'.join(sorted(r['diffs']))}" for r in rounds)}


def lines(channel: str, rng: random.Random) -> dict:
    cast = cast_of(channel)
    rounds, ans = [], []
    for n, rows, secs in ((3, 5, 7.0), (4, 6, 9.0)):
        who = rng.sample(cast, n)
        items = rng.sample(ALL_ITEMS, n)
        gap = 262 if n > 3 else 340
        x = lambda i: 540 + (i - (n - 1) / 2) * gap   # noqa: E731
        while True:
            order, rowsx = list(range(n)), []   # order[slot] = line in that slot
            for k in range(1, rows):
                for _ in range(1 if n == 3 else rng.choice([1, 2])):
                    j = rng.randrange(n - 1)
                    order[j], order[j + 1] = order[j + 1], order[j]
                rowsx.append({ln: x(sl) + rng.uniform(-40, 40) for sl, ln in enumerate(order)})
            ends = [order.index(i) for i in range(n)]
            ask = rng.randrange(n)
            if ends.index(ask) != ask and len(set(ends)) == n:   # the answer is never the one straight above
                break
        pts = []
        for i in range(n):
            p = [[round(x(i)), 600]]
            for k in range(1, rows):
                p.append([round(rowsx[k - 1][i]), round(600 + (1405 - 600) * k / rows)])
            p.append([round(x(ends[i])), 1405])
            pts.append(p)
        rounds.append({"who": who, "items": items, "ends": ends, "ask": ask, "pts": pts, "secs": secs})
        ans.append({"level": len(ans) + 1, "ask": items[ask], "who": NAME[who[ends.index(ask)]]})
    REV, TR = 2.6, 1.5
    t2a = 7.0 + REV
    t1b = t2a + 9.0
    tend = t1b + REV
    say = [{"id": "hook", "text": f"Who gets the {ans[0]['ask']}?", "at": 0.1, "speed": 1.12},
           {"id": "a1", "text": f"{ans[0]['who']}!", "at": 7.0 + TR + 0.1, "speed": 1.1},
           {"id": "l2", "text": f"Now, who gets the {ans[1]['ask']}?", "at": t2a + 0.15, "speed": 1.1},
           {"id": "a2", "text": f"{ans[1]['who']}!", "at": t1b + TR + 0.1, "speed": 1.1},
           {"id": "end", "text": "Did you get both?", "at": tend + 0.15, "speed": 1.08}]
    title = rng.choice([f"Who gets the {ans[0]['ask']}? 🤔", "Follow the lines 🤔", f"Who gets the {ans[0]['ask']}? Follow the line 🤔"])
    return {"scene": "lines", "P": {"rounds": rounds, "bg": rng.choice(BGS)}, "voice": SHOW[channel]["voice"], "say": say, "title": title,
            "description": "Follow the tangled lines with your eyes before the timer runs out. Two levels: three lines, then four.",
            "hashtags": ["#puzzle", "#brainteaser", "#cartoon"], "answer": {"levels": ans},
            "signature": "lines:" + ",".join(f"{a['ask']}>{a['who']}" for a in ans)}


def shadow(channel: str, rng: random.Random) -> dict:
    whos = rng.sample(cast_of(channel), 2)
    rounds, ans = [], []
    for who in whos:
        kind = KIND[who]
        diffs = OUTLINE[kind] if kind != "person" else ["ears", "hat", STYLE_DIFF[who]]
        opts = rng.sample(diffs, 3) + [""]
        rng.shuffle(opts)
        rounds.append({"who": who, "opts": opts, "secs": 7.0})
        ans.append({"level": len(ans) + 1, "who": NAME[who], "answer": "ABCD"[opts.index("")],
                    "others": {"ABCD"[i]: SAY_SHADOW[d] for i, d in enumerate(opts) if d}})
    REV = 2.3
    t2a = 7.0 + REV
    tend = t2a + 7.0 + REV
    say = [{"id": "hook", "text": "Find the real shadow!", "at": 0.1, "speed": 1.12},
           {"id": "a1", "text": f"It's {ans[0]['answer']}!", "at": 7.0 + 0.75, "speed": 1.1},
           {"id": "l2", "text": f"Now {ans[1]['who']}.", "at": t2a + 0.15, "speed": 1.1},
           {"id": "a2", "text": f"It's {ans[1]['answer']}!", "at": t2a + 7.0 + 0.75, "speed": 1.1},
           {"id": "end", "text": "Did you get both?", "at": tend + 0.15, "speed": 1.08}]
    title = rng.choice(["Find the real shadow 🔍", f"Which shadow is {NAME[whos[0]]}? 🔍", "Only one shadow is right 🔍"])
    return {"scene": "shadow", "P": {"rounds": rounds, "bg": rng.choice(BGS)}, "voice": SHOW[channel]["voice"], "say": say, "title": title,
            "description": "Four shadows, only one matches. Look closely: an ear, a hat, the hair. Two levels.",
            "hashtags": ["#puzzle", "#brainteaser", "#cartoon"], "answer": {"levels": ans},
            "signature": "shadow:" + ",".join(f"{r['who']}/{'+'.join(r['opts'])}" for r in rounds)}


def place(rng: random.Random, n: int) -> list[tuple[int, int]]:
    for _ in range(200):
        pts: list[tuple[int, int]] = []
        tries = 0
        while len(pts) < n and tries < 4000:
            tries += 1
            q = (rng.randint(95, 985), rng.randint(470, 1530))
            if all((q[0] - a) ** 2 + (q[1] - b) ** 2 >= 168 ** 2 for a, b in pts):
                pts.append(q)
        if len(pts) == n:
            return pts
    raise RuntimeError("could not place the things")


def count(channel: str, rng: random.Random) -> dict:
    cast = cast_of(channel)
    pets = [c for c in cast if KIND[c] in ("dog", "cat")]
    item = rng.choice(ALL_ITEMS)
    host = rng.choice(pets)
    rounds, ans = [], []
    # level 1: an item among other items
    n1 = rng.randint(7, 10)
    things = [{"kind": "item", "key": item} for _ in range(n1)] + [{"kind": "item", "key": rng.choice([i for i in ALL_ITEMS if i != item])} for _ in range(rng.randint(10, 12))]
    rounds.append({"ask": {"kind": "item", "key": item, "label": PLURAL[item]}, "things": things, "secs": 8.0})
    # level 2: the dogs (or cats) among the others
    who = rng.choice(pets)
    label = "DOGS" if KIND[who] == "dog" else "CATS"
    n2 = rng.randint(6, 9)
    others = [c for c in cast if KIND[c] != KIND[who]]
    things2 = [{"kind": "cast", "key": who} for _ in range(n2)] + [{"kind": "cast", "key": rng.choice(others)} for _ in range(rng.randint(7, 9))] + \
              [{"kind": "item", "key": rng.choice(ALL_ITEMS)} for _ in range(rng.randint(3, 4))]
    rounds.append({"ask": {"kind": "cast", "key": who, "label": label}, "things": things2, "secs": 9.0})
    for r in rounds:
        rng.shuffle(r["things"])
        for o, (x, y) in zip(r["things"], place(rng, len(r["things"]))):
            o.update(x=x, y=y, r=round(rng.uniform(-.5, .5), 2), ph=round(rng.uniform(0, 6.28), 2))
    ans = [{"level": 1, "ask": PLURAL[item], "count": n1}, {"level": 2, "ask": label, "count": n2}]
    REV, STEP = 2.9, .13
    t2a = 8.0 + REV
    t1b = t2a + 9.0
    tend = t1b + REV
    say = [{"id": "hook", "text": f"How many {PLURAL[item].lower()}?", "at": 0.1, "speed": 1.12},
           {"id": "a1", "text": f"{NUM[n1].capitalize()}!", "at": 8.0 + .35 + n1 * STEP, "speed": 1.1},
           {"id": "l2", "text": f"Now count the {label.lower()}!", "at": t2a + 0.15, "speed": 1.1},
           {"id": "a2", "text": f"{NUM[n2].capitalize()}!", "at": t1b + .35 + n2 * STEP, "speed": 1.1},
           {"id": "end", "text": "Did you get both?", "at": tend + 0.15, "speed": 1.08}]
    title = rng.choice([f"How many {PLURAL[item].lower()}? 🔢", "Count them before the timer ends 🔢", f"Can you count the {PLURAL[item].lower()}? 🔢"])
    return {"scene": "count", "P": {"rounds": rounds, "bg": rng.choice(BGS), "host": host}, "voice": SHOW[channel]["voice"], "say": say, "title": title,
            "description": "Count them before the timer runs out. Two levels. What were your numbers?",
            "hashtags": ["#puzzle", "#brainteaser", "#cartoon"], "answer": {"levels": ans},
            "signature": f"count:{item}{n1}:{label}{n2}:{who}"}


def spec(channel: str, fmt: str, seed: str) -> dict:
    rng = random.Random(f"{channel}:{fmt}:{seed}")
    return {"cups": cups, "odd": odd, "spot": spot, "lines": lines, "shadow": shadow, "count": count}[fmt](channel, rng)


if __name__ == "__main__":
    print(json.dumps(spec(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "x"), indent=1, ensure_ascii=False))
