"""Show words.json demand scores and the next picks after star/hello."""
import json

inv = json.load(open("channels/tentongues/words.json"))
words = inv if isinstance(inv, list) else inv.get("words", inv)
print("inventory size:", len(words))
scored = [(w.get("word"), w.get("demand", 0)) for w in words]
print("top 12 scored:", sorted(scored, key=lambda p: -p[1])[:12])
used_markers = ["star", "hello", "fire", "moon", "rice", "tea", "bread", "salt", "learn", "speak", "wind"]
unused = [w for w in words if w.get("word") not in used_markers]
print("next best unused:", [(w.get("word"), w.get("demand", 0)) for w in sorted(unused, key=lambda w: -w.get("demand", 0))[:8]])
