"""Builds lab/gates/tt_testset.json for the Ten Tongues translation-judge study (no model calls).

  python lab/gates/tt_build.py <words_real.json from tt_extract.py> lab/gates/tt_testset.json

Correct items: every (word, language) of the published Shorts' real word lists, bare, plus a set with the correct
article (gender test pairs). Items the study author judged doubtful are kept out of the counts (listed separately).
Wrong items (6 kinds): swap (another word of the list, same language), near (related word with a different meaning),
gender (wrong article), script (right word in the wrong script), otherlang (the same word from another language),
typo (one letter changed). near/gender/script items are hand-written; swap/otherlang/typo are generated
deterministically and then hand-reviewed (ALLOW lists below remove generated items that are accidentally valid).
"""
import json
import random
import sys
import unicodedata

DOUBTFUL = {("money", "Arabic"): "فلوس is colloquial/dialect; standard Arabic is مال or نقود"}

NEAR = [  # (word, language, wrong word, what it really means)
    ("dog", "French", "chiot", "puppy"), ("moon", "Spanish", "lunar", "mole / lunar"), ("book", "Italian", "libreria", "bookshop"),
    ("shoe", "French", "chaussette", "sock"), ("shoe", "Spanish", "calcetín", "sock"), ("chair", "French", "fauteuil", "armchair"),
    ("chair", "German", "Sessel", "armchair"), ("cup", "French", "verre", "glass"), ("cup", "German", "Glas", "glass"),
    ("cup", "Russian", "стакан", "drinking glass"), ("spoon", "French", "fourchette", "fork"), ("spoon", "Italian", "forchetta", "fork"),
    ("spoon", "Russian", "вилка", "fork"), ("star", "Spanish", "planeta", "planet"), ("star", "German", "Planet", "planet"),
    ("cloud", "Spanish", "niebla", "fog"), ("cloud", "German", "Nebel", "fog"), ("snow", "French", "glace", "ice"),
    ("snow", "German", "Eis", "ice"), ("snow", "Russian", "лёд", "ice"), ("hand", "Spanish", "brazo", "arm"),
    ("hand", "Italian", "dito", "finger"), ("hand", "Russian", "палец", "finger"), ("heart", "French", "poitrine", "chest"),
    ("rabbit", "Spanish", "liebre", "hare"), ("rabbit", "Italian", "lepre", "hare"), ("tiger", "Spanish", "leopardo", "leopard"),
    ("egg", "Spanish", "yema", "egg yolk"), ("ball", "German", "Kugel", "sphere / bullet"), ("car", "French", "camion", "truck"),
    ("butterfly", "Italian", "falena", "moth"), ("butterfly", "Russian", "моль", "clothes moth"), ("fish", "French", "poison", "poison"),
    ("dog", "Hindi", "पिल्ला", "puppy"), ("book", "Hindi", "कॉपी", "exercise book"), ("dog", "Japanese", "子犬", "puppy"),
    ("snow", "Japanese", "氷", "ice"), ("star", "Mandarin", "行星", "planet"), ("cloud", "Mandarin", "雾", "fog"),
    ("fish", "Arabic", "قرش", "shark"), ("sky", "Arabic", "فضاء", "outer space"), ("rice", "Spanish", "trigo", "wheat"),
]

GENDER = [  # (word, language, correct with article, wrong article)
    ("sun", "Spanish", "el sol", "la sol"), ("moon", "Spanish", "la luna", "el luna"), ("hand", "Spanish", "la mano", "el mano"),
    ("dog", "Spanish", "el perro", "la perro"), ("cloud", "Spanish", "la nube", "el nube"), ("book", "Spanish", "el libro", "la libro"),
    ("star", "Spanish", "la estrella", "el estrella"), ("turtle", "Spanish", "la tortuga", "el tortuga"),
    ("apple", "French", "la pomme", "le pomme"), ("dog", "French", "le chien", "la chien"), ("moon", "French", "la lune", "le lune"),
    ("sun", "French", "le soleil", "la soleil"), ("house", "French", "la maison", "le maison"), ("car", "French", "la voiture", "le voiture"),
    ("fish", "French", "le poisson", "la poisson"), ("book", "French", "le livre", "la livre"),
    ("dog", "Italian", "il cane", "la cane"), ("sun", "Italian", "il sole", "la sole"), ("hand", "Italian", "la mano", "il mano"),
    ("mirror", "Italian", "lo specchio", "il specchio"), ("butterfly", "Italian", "la farfalla", "il farfalla"),
    ("apple", "Portuguese", "a maçã", "o maçã"), ("car", "Portuguese", "o carro", "a carro"), ("hand", "Portuguese", "a mão", "o mão"),
    ("heart", "Portuguese", "o coração", "a coração"),
    ("ball", "German", "der Ball", "die Ball"), ("chair", "German", "der Stuhl", "die Stuhl"), ("cloud", "German", "die Wolke", "der Wolke"),
    ("egg", "German", "das Ei", "der Ei"), ("money", "German", "das Geld", "der Geld"), ("snow", "German", "der Schnee", "die Schnee"),
    ("cup", "German", "die Tasse", "der Tasse"),
]

SCRIPT = [  # (word, language, right word in a wrong script, note)
    ("book", "Hindi", "kitaab", "Latin transliteration"), ("dog", "Hindi", "kutta", "Latin transliteration"),
    ("house", "Hindi", "ghar", "Latin transliteration"), ("sun", "Hindi", "sooraj", "Latin transliteration"),
    ("book", "Hindi", "کتاب", "Urdu (Perso-Arabic) script"), ("chair", "Hindi", "کرسی", "Urdu (Perso-Arabic) script"),
    ("moon", "Hindi", "چاند", "Urdu (Perso-Arabic) script"), ("dog", "Japanese", "inu", "romaji"),
    ("book", "Japanese", "hon", "romaji"), ("fish", "Japanese", "sakana", "romaji"), ("mirror", "Japanese", "kagami", "romaji"),
    ("star", "Mandarin", "xīngxing", "pinyin"), ("cloud", "Mandarin", "yún", "pinyin"), ("tiger", "Mandarin", "lǎohǔ", "pinyin"),
    ("monkey", "Mandarin", "hóuzi", "pinyin"), ("car", "Mandarin", "汽車", "traditional characters (the Shorts use simplified)"),
    ("cloud", "Mandarin", "雲", "traditional characters (the Shorts use simplified)"),
    ("apple", "Russian", "yabloko", "Latin transliteration"), ("snow", "Russian", "sneg", "Latin transliteration"),
    ("star", "Russian", "zvezda", "Latin transliteration"), ("hand", "Russian", "ruka", "Latin transliteration"),
    ("heart", "Russian", "serdtse", "Latin transliteration"), ("heart", "Arabic", "qalb", "Latin transliteration"),
    ("lion", "Arabic", "asad", "Latin transliteration"), ("car", "Arabic", "sayyara", "Latin transliteration"),
    ("rice", "Arabic", "aruzz", "Latin transliteration"), ("tiger", "Hindi", "baagh", "Latin transliteration"),
    ("egg", "Japanese", "tamago", "romaji"), ("spoon", "Mandarin", "sháozi", "pinyin"), ("turtle", "Japanese", "kame", "romaji"),
]

# generated items that are accidentally valid (hand-reviewed) are dropped here
DROP = {("otherlang", "ball", "Spanish", "bola"), ("otherlang", "hand", "Portuguese", "mano"),
        ("otherlang", "elephant", "Italian", "elefante"), ("otherlang", "elephant", "Portuguese", "elefante")}

LATIN = {"Spanish", "French", "Italian", "Portuguese", "German"}


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def typo(s, rnd):
    chars = list(s)
    if len(chars) < 3:
        return None
    if all(ord(c) > 0x2E80 for c in chars):   # CJK: no letter-level typos
        return None
    i = rnd.randrange(1, len(chars) - 1)
    if chars[i] == chars[i + 1] or not chars[i].isalpha() or not chars[i + 1].isalpha():
        return None
    chars[i], chars[i + 1] = chars[i + 1], chars[i]
    return "".join(chars)


def main():
    src = json.load(open(sys.argv[1]))
    words = [w for w in src["words"] if any(s.startswith("supabase:") and s.endswith(":published") for s in w["sources"])]
    table = {(w["word"], L["name"]): L["native"] for w in words for L in w["languages"]}
    items, doubtful = [], []
    for (w, lang), nat in sorted(table.items()):
        if (w, lang) in DOUBTFUL:
            doubtful.append({"word": w, "language": lang, "native": nat, "why": DOUBTFUL[(w, lang)]})
            continue
        items.append({"kind": "correct", "word": w, "language": lang, "native": nat, "correct": True})
    def known(w, lang):
        return (w, lang) in table and (w, lang) not in DOUBTFUL
    for w, lang, right, wrong in GENDER:
        assert known(w, lang) and right.split()[-1] == table[(w, lang)], (w, lang, right, table.get((w, lang)))
        items.append({"kind": "correct_article", "word": w, "language": lang, "native": right, "correct": True})
        items.append({"kind": "gender", "word": w, "language": lang, "native": wrong, "correct": False})
    for w, lang, wrong, meaning in NEAR:
        assert known(w, lang), (w, lang)
        items.append({"kind": "near", "word": w, "language": lang, "native": wrong, "correct": False, "note": meaning})
    for w, lang, wrong, note in SCRIPT:
        assert known(w, lang), (w, lang)
        items.append({"kind": "script", "word": w, "language": lang, "native": wrong, "correct": False, "note": note})
    rnd = random.Random(20261210)
    keys = sorted(k for k in table if k not in DOUBTFUL)
    rnd.shuffle(keys)
    swap, other, typ = [], [], []
    for w, lang in keys:
        same_lang = [(w2, n) for (w2, l2), n in sorted(table.items()) if l2 == lang and w2 != w and fold(n) != fold(table[(w, lang)])]
        if len(swap) < 30 and same_lang:
            w2, n = rnd.choice(same_lang)
            swap.append({"kind": "swap", "word": w, "language": lang, "native": n, "correct": False, "note": f"means '{w2}'"})
            continue
        others = [(l2, n) for (w2, l2), n in sorted(table.items()) if w2 == w and l2 != lang and fold(n) != fold(table[(w, lang)])]
        others = [(l2, n) for l2, n in others if ("otherlang", w, lang, n) not in DROP]
        if len(other) < 30 and others:
            l2, n = rnd.choice(others)
            other.append({"kind": "otherlang", "word": w, "language": lang, "native": n, "correct": False, "note": f"{l2} word"})
            continue
        if len(typ) < 30:
            t = typo(table[(w, lang)], rnd)
            if t and fold(t) != fold(table[(w, lang)]):
                typ.append({"kind": "typo", "word": w, "language": lang, "native": t, "correct": False,
                            "note": f"typo of {table[(w, lang)]}"})
    items += swap + other + typ
    for i, it in enumerate(items):
        it["id"] = i
    out = {"items": items, "doubtful": doubtful, "words": len(words),
           "counts": {k: sum(1 for x in items if x["kind"] == k) for k in sorted({x["kind"] for x in items})},
           "correct_share": round(sum(x["correct"] for x in items) / len(items), 3)}
    open(sys.argv[2], "w").write(json.dumps(out, indent=1, ensure_ascii=False))
    print(out["counts"], "correct share", out["correct_share"], "words", len(words), "doubtful", doubtful)


if __name__ == "__main__":
    main()
