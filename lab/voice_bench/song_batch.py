"""lab/voice_bench/song_batch.py: measure Ten Tongues song mode outside the daily job (free runners, posts nothing).

  python song_batch.py sing <word> <seed> --out dir     one song, production settings (lab/chant/song.json) and gate
  python song_batch.py recheck <dir with wavs> --out dir  run today's gate again over songs made earlier

Must run in the song venv (lab/chant/song.py ensure_env): `python song_batch.py env` prints its python.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "kit"), str(HERE.parent / "chant")]
CFG = json.loads((HERE.parent / "chant" / "song.json").read_text())
LANDS = {**CFG["countries"], "tr": "Turkey"}
# word -> (code, native, kana or guide, what the singer reads); crab and bread test the guide spelling
WORDS = {
    "dad": [("hi", "पापा", "पापा", "Pahpah"), ("ja", "お父さん", "おとうさん", "Ohtohsahn"), ("de", "Papa", "Papa", "Papa")],
    "chocolate": [("ja", "チョコレート", "チョコレート", "Chohkohrehtoh"), ("ru", "шоколад", "шоколад", "Shahkahlaht"),
                  ("ar", "شوكولاتة", "شوكولاتة", "Shokolata")],
    "moon": [("es", "luna", "luna", "luna"), ("de", "Mond", "Mond", "Mond"), ("fr", "lune", "lune", "lune")],
    "crab": [("es", "cangrejo", "kahn-GREH-hoh", "Kahngrehhoh"), ("de", "Krabbe", "KRAH-buh", "Krahbuh"), ("ru", "краб", "краб", "Krahb")],
    "bread": [("it", "pane", "PAH-neh", "Pahneh"), ("de", "Brot", "BROHT", "Broht"), ("ja", "パン", "パン", "Pahn")],
    "milk": [("es", "leche", "leche", "leche"), ("de", "Milch", "Milch", "Milch"), ("ru", "молоко", "молоко", "Mahlahkoh")],
}


def spec(word: str) -> tuple[str, list[dict]]:
    up = lambda s: s[0].upper() + s[1:]  # noqa: E731
    rows = WORDS[word]
    text = ["[Verse]"] + [f"{up(r[3])}, {up(r[3])}, they say it in {LANDS[r[0]]}" for r in rows]
    text += ["", "[Chorus]", f"Can you guess the word? It's {word}!"]
    words = [{"code": c, "native": n, "also": [k], "roman": s, "land": LANDS[c]} for c, n, k, s in rows]
    return "\n".join(text) + "\n", words + [{"code": "en", "native": word, "roman": word}]


def show(name: str, m: dict) -> None:
    print(name, "PASS" if all(c["pass"] for c in m["checks"]) else "fail",
          [(c["code"], c["heard"], c["cer"], c["pass"]) for c in m["checks"]], "|", " ".join(w["w"] for w in m["words"]), flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["sing", "recheck", "env"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--out", default="out/songs")
    a = ap.parse_args()
    out = Path(a.out)
    if a.mode == "env":
        import song
        print(*song.ensure_env(CFG))
        return
    out.mkdir(parents=True, exist_ok=True)
    if a.mode == "sing":
        import os
        text, words = spec(a.args[0])
        job = {"caption": CFG["caption"], "lyrics": text, "bpm": CFG["bpm"], "duration": CFG["duration_s"],
               "vocal_language": CFG["vocal_language"], "seeds": [int(a.args[1])], "words": words, "cer_max": CFG["cer_max"],
               "whisper": CFG["whisper"], "model": CFG["model"], "steps": CFG["steps"], "guidance": CFG["guidance"],
               "shift": CFG["shift"], "repo": os.environ.get("SONG_REPO", "/tmp/ace-step"), "out": str(out.resolve())}
        (out / "job.json").write_text(json.dumps(job, ensure_ascii=False))
        subprocess.run([sys.executable, str(HERE.parent / "kit" / "voice_song.py"), str(out / "job.json")], check=True)
        show(f"{a.args[0]} s{a.args[1]}", json.loads((out / f"s{a.args[1]}.json").read_text()))
        return
    import voice_song as v
    from demucs.pretrained import get_model
    from faster_whisper import WhisperModel
    asr, sep = WhisperModel(CFG["whisper"], device="cpu", compute_type="int8"), get_model("htdemucs").eval()
    variants = json.loads((HERE / "texts.json").read_text())["song"]["variants"]
    res = {}
    for wav in sorted(Path(a.args[0]).rglob("sft_*.wav")):
        _, var, seed = wav.stem.split("_")
        lands = [ln.split(" in ")[-1] for ln in variants[var]["lyrics"].splitlines() if "they say it in" in ln]
        words = [{**w, **({"land": lands[i]} if i < len(lands) else {})} for i, w in enumerate(variants[var]["words"])]
        res[f"{var}_{seed}"] = m = v.measure(asr, sep, wav, words, CFG["cer_max"])
        show(f"{var} {seed}", m)
    (out / "recheck.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
