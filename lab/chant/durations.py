"""Print trimmed durations of every chant word (voices cached). Usage: lab/chant/durations.py <id>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build as B  # noqa: E402

d, out = B.load(sys.argv[1])
seen = set()
for e in B.plan(d):
    k = (e["text"], e["spec"]["voice"])
    if k in seen:
        continue
    seen.add(k)
    c = B.trim(B.synth(e["text"], e["spec"], out / "voice_cache"))
    print(f"{e['text']:12s} {e['spec']['voice']:9s} {len(c) / 24000:.2f}s onset {B.onset_s(c):.3f}")
