"""lab/voice_bench/design.py: designed reference voices + Chatterbox test lines (2026-12-17). Samples only, nothing posted.

  design  python design.py design --key K --out out/vd     (qwen-tts venv)   -> out/vd/K/ref<seed>.wav + .txt
  sample  python design.py sample --key K --out out/vd     (chatterbox venv) -> out/vd/K/ref<seed>.test<i>.wav
Pick by ear; the chosen ref is copied to lab/assets/voices/ (explain) or lab/assets/voices/toon/ (cartoons).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CFG = json.loads((HERE / "designs.json").read_text())
CHANNELS = json.loads((HERE.parent / "assets/voices/channels.json").read_text())["channels"]


def spec(key: str) -> tuple[str, list[int], dict]:
    v = CFG["voices"][key]
    if v.get("from_channel"):
        c = CHANNELS[key]
        seeds = [c["seed"]] + [s for s in CFG["seeds"] if s != c["seed"]][:2]
        return c["design"], seeds, v
    return v["design"], CFG["seeds"], v


def _trim(a, sr: int, thr: float = 0.02):
    import numpy as np
    win = int(0.01 * sr)
    n = max(1, len(a) // win)
    rms = np.sqrt((a[: n * win].reshape(n, win) ** 2).mean(axis=1))
    loud = np.nonzero(rms > thr * (rms.max() or 1))[0]
    if not len(loud):
        return a
    return a[max(0, loud[0] * win - int(0.05 * sr)): min(len(a), (loud[-1] + 1) * win + int(0.2 * sr))]


def design(key: str, out: Path) -> None:
    import numpy as np
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel
    text, seeds, v = spec(key)
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", device_map="cpu", dtype=torch.float32)
    d = out / key
    d.mkdir(parents=True, exist_ok=True)
    for seed in seeds:
        torch.manual_seed(seed)
        np.random.seed(seed)
        wavs, sr = m.generate_voice_design(text=[v["ref_text"]], language=["English"], instruct=[text])
        a = _trim(np.asarray(wavs[0], np.float32).reshape(-1), sr)
        sf.write(d / f"ref{seed}.wav", a, sr)
        (d / f"ref{seed}.txt").write_text(v["ref_text"])
        print(key, seed, f"{len(a) / sr:.1f}s", flush=True)


def sample(key: str, out: Path) -> None:
    import torch
    import torchaudio
    from chatterbox.tts import ChatterboxTTS
    m = ChatterboxTTS.from_pretrained(device="cpu")
    _, _, v = spec(key)
    d = out / key
    for ref in sorted(d.glob("ref*.wav")):
        if ".test" in ref.name:
            continue
        for i, line in enumerate(v["test"]):
            for ex in (0.5, 0.7):
                torch.manual_seed(7)
                w = m.generate(line, audio_prompt_path=str(ref), exaggeration=ex, cfg_weight=0.5 if ex == 0.5 else 0.35)
                torchaudio.save(str(d / f"{ref.stem}.test{i}.ex{ex}.wav"), w.cpu(), m.sr)
        print(key, ref.name, "sampled", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["design", "sample", "keys"])
    ap.add_argument("--key")
    ap.add_argument("--out", type=Path, default=Path("out/vd"))
    a = ap.parse_args()
    if a.step == "keys":
        print(json.dumps(CFG["run"]))
    else:
        globals()[a.step](a.key, a.out)
