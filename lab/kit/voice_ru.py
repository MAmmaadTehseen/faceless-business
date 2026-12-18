"""lab/kit/voice_ru.py: Russian words that are said right (2026-12-18).

Why: a viewer reported seven mispronounced Russian words and two speech recognisers agreed. Piper ru_RU-denis got 5 of
21 takes of those words right ("рыба" was heard as "рабах", "мёд" as "нет"); Qwen3-TTS (Apache 2.0) got 23 of 28.

say(text, spec, wav): Qwen3-TTS speaks the word, faster-whisper (MIT) listens, and a misheard take is said again (up to
TAKES). When no take is understood it raises MisheardWord: a wrong word is never used.
spec: {"backend": "qwen-ru", "ref": "ru_f" | "ru_m"}; refs are lab/assets/voices/<ref>.wav + .txt, synthetic voices made
by Qwen VoiceDesign from a text description (no real person). Everything runs in its own venv (torch pins differ from the
render env), built on first use, and one worker process keeps the models loaded for the whole Short.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
VOICES = HERE.parent / "assets/voices"
ENV = Path(os.environ.get("RU_VOICE_ENV", "/tmp/ruvoice"))
TORCH = ["torch==2.15.0", "torchaudio==2.11.0"]   # pinned: torch 2.16 removed parts these libraries use
TAKES = 6
MAX_CER = 0.2
DESIGN = {"ru_f": "Native Russian woman, about 30, friendly clear teacher, standard Moscow accent, speaks slowly and distinctly.",
          "ru_m": "Native Russian man, about 40, warm clear teacher, standard Moscow accent, speaks slowly and distinctly."}
REF_TEXT = "Здравствуйте! Сегодня мы вместе выучим несколько простых русских слов. Слушайте внимательно и повторяйте за мной."
_PROC = None


class MisheardWord(RuntimeError):
    """No take of this word was understood."""


def sounds(s: str) -> str:
    """Letters as they sound, so correct Russian is not a miss: final devoicing (мёд = мет), unstressed o/a, ё/е."""
    out = []
    for w in re.findall(r"[а-я]+", s.lower().replace("ё", "е")):
        w = re.sub(r"[бвгджз](?=ь?$)", lambda m: dict(zip("бвгджз", "пфктшс"))[m.group(0)], w)
        out.append(w.replace("о", "а").replace("ь", "").replace("ъ", "").replace("тся", "ца"))
    return "".join(out)


def cer(want: str, got: str) -> float:
    a, b = sounds(want), sounds(got)
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        q = [i]
        for j, y in enumerate(b, 1):
            q.append(min(p[j] + 1, q[-1] + 1, p[j - 1] + (x != y)))
        p = q
    return p[-1] / max(1, len(a))


def ensure_env() -> Path:
    py = ENV / "bin/python"
    if (ENV / "ready").exists():
        return py
    pip, cpu = [str(ENV / "bin/pip"), "install", "-q"], ["--index-url", "https://download.pytorch.org/whl/cpu"]
    for cmd in ([sys.executable, "-m", "venv", "--clear", str(ENV)], pip + TORCH + cpu,
                pip + ["qwen-tts==0.1.1", "faster-whisper==1.2.1", "soundfile", "numpy"],
                pip + ["--force-reinstall", "--no-deps"] + TORCH + cpu):
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=1200)
        if r.returncode:
            raise RuntimeError(f"Russian voice env: {' '.join(cmd[:4])} failed: {(r.stderr or r.stdout)[-600:]}")
    (ENV / "ready").touch()
    return py


def _ask(job: dict) -> dict:
    global _PROC
    if _PROC is None or _PROC.poll() is not None:
        # the Short jobs set HF_HUB_OFFLINE once Kokoro is cached; these models download into their own folder
        env = {k: v for k, v in os.environ.items() if k not in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "PYTHONPATH")}
        env["HF_HOME"] = str(ENV / "hf")
        _PROC = subprocess.Popen([str(ensure_env()), str(Path(__file__).resolve()), "worker"], stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, text=True, env=env)
    _PROC.stdin.write(json.dumps(job, ensure_ascii=False) + "\n")
    _PROC.stdin.flush()
    for line in _PROC.stdout:          # model libraries may print; only our own lines count
        if line.startswith("@@"):
            r = json.loads(line[2:])
            if r.get("error"):
                raise RuntimeError("Russian voice: " + r["error"])
            return r
    raise RuntimeError(f"Russian voice worker stopped (exit {_PROC.poll()})")


def say(text: str, spec: dict, wav: Path) -> dict:
    r = _ask({"text": text, "ref": spec.get("ref"), "design": spec.get("design"), "wav": str(wav)})
    print(f"ru voice: {text!r} {r['takes']} take(s), heard {r['heard']!r}, miss {r['cer']:.2f}", flush=True)
    if r["cer"] > MAX_CER:
        raise MisheardWord(f"{text!r} not understood in {r['takes']} takes (best heard as {r['heard']!r})")
    return r


def close() -> None:
    """Free the models' memory (about 8 GB) before the render."""
    global _PROC
    if _PROC is not None:
        _PROC.stdin.close()
        _PROC.wait(timeout=60)
        _PROC = None


def worker() -> None:
    out, sys.stdout = sys.stdout, sys.stderr
    import numpy as np
    import soundfile as sf
    import torch
    from faster_whisper import WhisperModel
    from qwen_tts import Qwen3TTSModel

    def patient(load):
        """Hugging Face rate-limits runners (429): wait and try again instead of losing the Short."""
        for wait in (20, 60, 150, None):
            try:
                return load()
            except Exception as e:  # noqa: BLE001
                if wait is None:
                    raise
                print(f"model not loaded ({type(e).__name__}: {str(e)[:150]}); again in {wait} s", flush=True)
                time.sleep(wait)
    ears = patient(lambda: WhisperModel("large-v3-turbo", device="cpu", compute_type="int8"))
    models, prompts = {}, {}

    def model(kind):
        if kind not in models:
            models[kind] = patient(lambda: Qwen3TTSModel.from_pretrained(f"Qwen/Qwen3-TTS-12Hz-1.7B-{kind}", device_map="cpu", dtype=torch.float32))
        return models[kind]

    def speak(job, seed):
        torch.manual_seed(seed)
        t = job["text"].strip()
        t = t[:1].upper() + t[1:] + ("" if t[-1:] in ".!?" else ".")
        kw = dict(text=t, language="Russian", max_new_tokens=60 + 12 * len(t))
        if job.get("design"):
            a, sr = model("VoiceDesign").generate_voice_design(instruct=DESIGN[job["design"]], **kw)
        else:
            ref = job["ref"]
            if ref not in prompts:
                prompts[ref] = model("Base").create_voice_clone_prompt(ref_audio=str(VOICES / f"{ref}.wav"), ref_text=(VOICES / f"{ref}.txt").read_text().strip())
            a, sr = model("Base").generate_voice_clone(voice_clone_prompt=prompts[ref], **kw)
        return np.asarray(a[0], np.float32).reshape(-1), sr

    for line in sys.stdin:
        job = json.loads(line)
        try:
            best = None
            for k in range(TAKES):
                a, sr = speak(job, 11 + k)
                x = np.interp(np.arange(0, len(a), sr / 16000), np.arange(len(a)), a).astype(np.float32)
                x = np.concatenate([np.zeros(8000, np.float32), x, np.zeros(8000, np.float32)])
                heard = " ".join(s.text for s in ears.transcribe(x, language="ru", beam_size=5, condition_on_previous_text=False)[0]).strip()
                c = cer(job["text"], heard)
                if best is None or c < best[0]:
                    best = (c, heard, a, sr)
                if c == 0:
                    break
            sf.write(job["wav"], best[2], best[3])
            r = {"cer": best[0], "heard": best[1], "takes": k + 1}
        except Exception as e:  # noqa: BLE001
            r = {"error": f"{type(e).__name__}: {str(e)[:300]}"}
        out.write("@@" + json.dumps(r, ensure_ascii=False) + "\n")
        out.flush()


if __name__ == "__main__" and sys.argv[1:] == ["worker"]:
    worker()
