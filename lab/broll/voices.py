"""lab/broll/voices.py: voice bake-off for the explain Shorts (EV sprint 1, 2026-12-10).

Owner: "forget the personal clone, get voices that do not sound AI and that we can use". Every engine reads the
SAME Escape Velocity narration on a CPU GitHub runner; the owner listens and picks. Each result records the
model's licence as its Hugging Face model card states it (read live) and the speed (real-time factor).

Usage: python lab/broll/voices.py --engine kokoro|chatterbox|orpheus --input lab/broll/inputs/ev1.json --out out/voices
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf


def hf_license(repo: str) -> str:
    try:
        with urllib.request.urlopen(f"https://huggingface.co/api/models/{repo}", timeout=20) as r:
            d = json.loads(r.read())
        return (d.get("cardData") or {}).get("license") or next((t[8:] for t in d.get("tags", []) if t.startswith("license:")), "unknown")
    except Exception as e:
        return f"lookup failed: {type(e).__name__}"


def save(out: Path, name: str, audio: np.ndarray, sr: int, meta: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    wav = out / f"{name}.wav"
    sf.write(wav, audio.astype(np.float32), sr)
    # same loudness for every candidate so the comparison is fair
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(wav), "-af", "loudnorm=I=-14:TP=-1.5", "-ar", "48000",
                    "-b:a", "192k", str(out / f"{name}.mp3")], check=True)
    wav.unlink()
    meta["seconds"] = round(len(audio) / sr, 2)
    (out / f"{name}.json").write_text(json.dumps(meta, indent=1))
    print(name, json.dumps(meta), flush=True)


def kokoro(text: str, out: Path) -> None:
    from kokoro import KPipeline
    lic = hf_license("hexgrad/Kokoro-82M")
    for voice, speed in [("af_heart", 1.15), ("am_michael", 1.1), ("am_fenrir", 1.1), ("bm_george", 1.1), ("am_puck", 1.1)]:
        pipe = KPipeline(lang_code=voice[0], repo_id="hexgrad/Kokoro-82M")
        t0 = time.time()
        chunks = [r.audio.numpy() for r in pipe(text, voice=voice, speed=speed)]
        a = np.concatenate(chunks)
        save(out, f"kokoro-{voice}", a, 24000, {"engine": "Kokoro-82M", "voice": voice, "licence": lic,
                                                  "rtf": round((time.time() - t0) / (len(a) / 24000), 2)})


def chatterbox(text: str, out: Path) -> None:
    import torch
    from chatterbox.tts import ChatterboxTTS
    lic = hf_license("ResembleAI/chatterbox")
    m = ChatterboxTTS.from_pretrained(device="cpu")
    for name, exag, cfg in [("chatterbox-calm", 0.4, 0.5), ("chatterbox-lively", 0.7, 0.4)]:
        t0 = time.time()
        parts = []
        for s in [x for x in text.split("\n") if x.strip()]:      # sentence by sentence: steadier on CPU
            with torch.inference_mode():
                w = m.generate(s, exaggeration=exag, cfg_weight=cfg)
            parts.append(w.squeeze(0).numpy())
            parts.append(np.zeros(int(0.12 * m.sr), np.float32))
        a = np.concatenate(parts)
        save(out, name, a, m.sr, {"engine": "Chatterbox (Resemble AI)", "voice": "built-in default", "exaggeration": exag,
                                  "licence": lic, "rtf": round((time.time() - t0) / (len(a) / m.sr), 2)})


def orpheus(text: str, out: Path) -> None:
    from orpheus_cpp import OrpheusCpp
    lic = hf_license("canopylabs/orpheus-3b-0.1-ft")
    o = OrpheusCpp(verbose=False, lang="en")
    for voice in ("tara", "leo", "dan"):
        t0 = time.time()
        parts = []
        for s in [x for x in text.split("\n") if x.strip()]:
            sr, samples = o.tts(s, options={"voice_id": voice})
            a = np.asarray(samples, dtype=np.float32).reshape(-1)
            if a.dtype != np.float32 or np.abs(a).max() > 2:
                a = a / 32768.0
            parts += [a, np.zeros(int(0.12 * sr), np.float32)]
        a = np.concatenate(parts)
        save(out, f"orpheus-{voice}", a, sr, {"engine": "Orpheus 3B (Canopy Labs), GGUF on CPU", "voice": voice,
                                              "licence": lic, "rtf": round((time.time() - t0) / (len(a) / sr), 2)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True, choices=["kokoro", "chatterbox", "orpheus"])
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    d = json.loads(Path(a.input).read_text())
    text = "\n".join(d["narration"])
    {"kokoro": kokoro, "chatterbox": chatterbox, "orpheus": orpheus}[a.engine](text, Path(a.out))


if __name__ == "__main__":
    main()
