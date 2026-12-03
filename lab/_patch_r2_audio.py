"""Round 2: phrase-aware caption chunking + width with real word gaps (judge note 7)."""
p = 'lab/kit/audio.py'
s = open(p).read()
a = s.index('        chunk: list[dict] = []\n        chunks = []')
b = s.index('        for c in chunks:\n            events.append')
new = '''        chunks = chunk_phrases(merged, max_words, max_width, width_fn)
'''
s = s[:a] + new + s[b:]
s = s.replace('''def caption_events(''', '''FUNCTION_WORDS = {"a", "an", "the", "to", "of", "and", "or", "but", "in", "on", "at", "for", "so", "its",
                  "it's", "is", "it", "that", "than", "with", "by", "from", "round", "never", "watch"}


def _ends(t: dict) -> bool:
    return t["t"][-1] in ".!?:,;"


def chunk_phrases(toks: list[dict], max_words: int = 3, max_width: float = 810, width_fn=None) -> list[list[dict]]:
    """Split one paragraph's tokens into 2-3 word caption chunks.
    - break after sentence/clause punctuation;
    - never end a chunk on a function word ("to", "the", "and"...) unless punctuation follows it,
      so "to / 170" cannot happen: the function word moves to the next chunk;
    - never leave a single-word chunk if it can join a neighbour (max 4 words, width permitting);
    - width_fn(list_of_texts) must stay <= max_width."""
    fits = (lambda ws: width_fn([w["t"] for w in ws]) <= max_width) if width_fn else (lambda ws: True)
    chunks: list[list[dict]] = []
    cur: list[dict] = []
    for t in toks:
        if cur and not fits(cur + [t]):
            chunks.append(cur)
            cur = []
        cur.append(t)
        if _ends(t) or len(cur) >= max_words:
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    # move a trailing function word to the next chunk
    for i in range(len(chunks) - 1):
        c = chunks[i]
        while len(c) > 1 and not _ends(c[-1]) and c[-1]["t"].lower().strip(",.") in FUNCTION_WORDS \\
                and fits([c[-1]] + chunks[i + 1]) and len(chunks[i + 1]) < max_words + 1:
            chunks[i + 1].insert(0, c.pop())
    # absorb single-word chunks into a neighbour within the same clause
    out: list[list[dict]] = []
    for c in chunks:
        if out and len(c) == 1 and not _ends(out[-1][-1]) and len(out[-1]) < max_words + 1 and fits(out[-1] + c):
            out[-1] = out[-1] + c
        elif out and len(out[-1]) == 1 and not _ends(out[-1][-1]) and len(c) < max_words + 1 and fits(out[-1] + c):
            out[-1] = out[-1] + c
        else:
            out.append(c)
    return [c for c in out if c]


def caption_events(''')
open(p, 'w').write(s)

p = 'lab/kit/build.py'
s = open(p).read()
s = s.replace('''def cap_width_fn(size=80):
    from PIL import ImageFont
    font = ImageFont.truetype(str(REPO / "assets/fonts/ofl/Poppins-ExtraBold.ttf"), size)
    return lambda s: font.getlength(s) + 28''', '''def cap_width_fn(size=80, gap=30, pad=12):
    """Caption width as drawn by kit/text.tsx Captions: words + fixed gaps + the box padding."""
    from PIL import ImageFont
    font = ImageFont.truetype(str(REPO / "assets/fonts/ofl/Poppins-ExtraBold.ttf"), size)
    return lambda words: sum(font.getlength(w) for w in words) + gap * (len(words) - 1) + 2 * pad''')
s = s.replace('''    events = audio.caption_events(timings, getattr(spec, "SUBS", None), width_fn=cap_width_fn())''',
              '''    cap = getattr(spec, "CAP", {"size": 80})
    events = audio.caption_events(timings, getattr(spec, "SUBS", None), width_fn=cap_width_fn(cap["size"]))''')
open(p, 'w').write(s)

p = 'lab/s_planet.py'
s = open(p).read()
s = s.replace('''def _label_width(text: str, size: int = 32) -> float:''', '''@__import__("functools").lru_cache(maxsize=None)
def _label_width(text: str, size: int = 32) -> float:''')
open(p, 'w').write(s)
print('ok')
