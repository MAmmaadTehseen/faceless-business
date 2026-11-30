"""Score the Ten Tongues word inventory by YouTube search demand (growth loop, 2026-11-30).

Evidence: the channel's only traction is search-shaped Shorts ("Rice in Russian: ris", 921
views, 5x the network median). YouTube autocomplete shows the words people actually type:
"hello in russian" has 10 completions in all 10 languages, "wind in german" has 0. The
pipeline currently picks words in fixed inventory order, so high-demand words (hello, good,
new, water) sit behind low-demand nouns (fire, earth, sea) that are released first.

This script queries autocomplete once per (word, language) pair and writes the aggregate
score into channels/tentongues/words.json as a `demand` field (sum of completions) plus
`demand_top` (the best single-language count, the least noisy signal at low n). pick_word
then prefers unused words by demand. Keyless, read-only, no model calls; safe to re-run
monthly or after adding words.

Usage:
    PYTHONPATH=. .venv/bin/python scripts/word_demand.py            # score and write
    PYTHONPATH=. .venv/bin/python scripts/word_demand.py --dry-run  # print only
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.search_demand import suggestions  # noqa: E402

WORDS = ROOT / "channels" / "tentongues" / "words.json"


def language_names() -> list[str]:
    cfg = json.loads((ROOT / "channels" / "tentongues" / "channel.json").read_text())
    return [l["name"] for l in cfg["languages"]]


def score_word(word: str, languages: list[str]) -> tuple[int, int]:
    """(total completions across languages, best single-language count)."""
    counts = [len(suggestions(f"{word} in {lang}")) for lang in languages]
    return sum(counts), max(counts or [0])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="print scores without writing")
    args = parser.parse_args()

    data = json.loads(WORDS.read_text())
    languages = language_names()
    entries = data["words"]
    for i, entry in enumerate(entries):
        if "demand" in entry and "demand_top" in entry and not args.dry_run:
            continue  # already scored; re-running only fills gaps or new words
        total, top = score_word(entry["word"], languages)
        entry["demand"] = total
        entry["demand_top"] = top
        if i % 25 == 0 or args.dry_run:
            print(f"{entry['word']:<12} total={total:<3} top={top}")

    if args.dry_run:
        ranked = sorted(entries, key=lambda e: -e.get("demand", 0))
        print("\nTop 15 by demand:")
        for e in ranked[:15]:
            print(f"  {e['demand']:>4}  {e['word']}")
        return 0

    WORDS.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    scored = sum(1 for e in entries if "demand" in e)
    print(f"wrote demand scores for {scored}/{len(entries)} words to {WORDS.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
