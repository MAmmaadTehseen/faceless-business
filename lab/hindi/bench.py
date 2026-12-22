"""lab/hindi/bench.py <engine> <voice> [--ref wav]: one Hindi narration take per engine/voice, for listening tests.
Engines (all free, commercial use allowed, CPU on a GitHub runner; nothing is posted, no secrets):
  kokoro   Kokoro-82M Hindi voices (Apache 2.0), the baseline we already use for single words
  veena    Maya Research Veena 3B (Apache 2.0) from a GGUF build through llama.cpp, SNAC decoder (MIT)
  chatter  Resemble Chatterbox Multilingual V3 Hindi finetune (MIT); voice "builtin" or a reference clip
Output: out/hv/<engine>-<voice>.wav (+ .json with per-line times), 24 kHz mono."""
import json
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "out/hv"
SR = 24000
GAP = 0.22


def lines():
    return json.loads((HERE / "script.json").read_text())["lines"]


def trim(a, pad=0.04):
    """Cut leading/trailing silence, keep a short pad."""
    a = np.asarray(a, np.float32).reshape(-1)
    loud = np.nonzero(np.abs(a) > 0.02 * max(1e-6, np.abs(a).max()))[0]
    if not len(loud):
        return a
    return a[max(0, loud[0] - int(pad * SR)):loud[-1] + int(pad * SR)]


def kokoro(voice, _ref):
    from kokoro import KPipeline
    pipe = KPipeline(lang_code="h", repo_id="hexgrad/Kokoro-82M")
    for ln in lines():
        yield np.concatenate([np.asarray(r.audio) for r in pipe(ln["text"], voice=voice, speed=1.0)])


def veena(voice, _ref):
    import torch
    from huggingface_hub import hf_hub_download
    from llama_cpp import Llama
    from snac import SNAC
    from tokenizers import Tokenizer
    tok = Tokenizer.from_file(hf_hub_download("maya-research/Veena", "tokenizer.json"))
    llm = Llama(model_path=hf_hub_download("Mungert/Veena-GGUF", "Veena-q8_0.gguf"), n_ctx=4096, n_threads=4, verbose=False)
    snac = SNAC.from_pretrained("hubertsiuzdak/snac_24khz").eval()
    SOS, EOS, SOH, EOH, SOA, EOA, BASE = 128257, 128258, 128259, 128260, 128261, 128262, 128266
    for ln in lines():
        ids = tok.encode(f"<spk_{voice}> {ln['text']}", add_special_tokens=False).ids
        assert ids[0] >= 156940, f"speaker token not found: {ids[:4]}"
        prompt = [SOH, *ids, EOH, SOA, SOS]
        cap = min(int(len(ln["text"]) * 1.8) * 7 + 21, 1750)
        best = None
        for take in range(3):   # a take that stops early or runs to the cap is said again
            codes, t0 = [], time.time()
            for t in llm.generate(prompt, top_k=50, top_p=0.9, min_p=0.0, temp=0.4, repeat_penalty=1.05, reset=True):
                if t in (EOS, EOA) or len(codes) >= cap:
                    break
                if BASE <= t < BASE + 7 * 4096:
                    codes.append(t)
            n = len(codes) // 7 * 7
            print(f"veena {ln['id']} take {take}: {n} tokens in {time.time() - t0:.0f}s ({n / max(1e-6, time.time() - t0):.1f} tok/s)", flush=True)
            sec, want = n / 7 / 12.0, len(ln["text"].split()) / 2.7   # ~2.7 Hindi words a second
            if best is None or abs(sec - want) < abs(best[1] - want):
                best = (codes[:n], sec)
            if n < cap - 7 and 0.55 * want < sec < 1.9 * want:
                best = (codes[:n], sec)
                break
        c, lv = best[0], [[], [], []]
        for i in range(0, len(c), 7):
            f = [c[i + k] - BASE - k * 4096 for k in range(7)]
            lv[0] += [f[0]]
            lv[1] += [f[1], f[4]]
            lv[2] += [f[2], f[3], f[5], f[6]]
        ok = all(0 <= x < 4096 for l in lv for x in l)
        assert ok and lv[0], f"bad audio tokens for {ln['id']}"
        with torch.no_grad():
            yield snac.decode([torch.tensor(l, dtype=torch.int32)[None] for l in lv]).squeeze().clamp(-1, 1).numpy()


def chatter(voice, ref):
    import torch
    sys.path.insert(0, "/tmp/cbhi")
    from chatterbox.src.chatterbox.tts import ChatterboxTTS
    m = ChatterboxTTS.from_pretrained("cpu")
    kw = {"exaggeration": 0.5, "temperature": 0.8, "cfg_weight": 0.5, "language_id": "hi"}
    if ref:
        a, sr = sf.read(ref)
        cut = "/tmp/ref.wav"
        sf.write(cut, a[:int(12 * sr)], sr)   # the first 12 s is enough to copy a voice
        m.prepare_conditionals(cut, exaggeration=0.5)
    for i, ln in enumerate(lines()):
        torch.manual_seed(7 + i)
        w = m.generate(ln["text"], **{**kw, "exaggeration": 0.6 if i == 0 else 0.5})
        a = w.squeeze(0).cpu().numpy()
        yield a if m.sr == SR else np.interp(np.arange(0, len(a), m.sr / SR), np.arange(len(a)), a)


def main():
    engine, voice = sys.argv[1], sys.argv[2]
    ref = sys.argv[sys.argv.index("--ref") + 1] if "--ref" in sys.argv else None
    OUT.mkdir(parents=True, exist_ok=True)
    parts, times, t = [], [], 0.0
    t0 = time.time()
    for ln, a in zip(lines(), {"kokoro": kokoro, "veena": veena, "chatter": chatter}[engine](voice, ref)):
        a = trim(a)
        times.append({"id": ln["id"], "text": ln["text"], "start": round(t, 3), "end": round(t + len(a) / SR, 3)})
        parts += [a, np.zeros(int(GAP * SR), np.float32)]
        t += len(a) / SR + GAP
    full = np.concatenate(parts[:-1])
    full = full / max(1e-6, np.abs(full).max()) * 0.89
    name = f"{engine}-{voice}"
    sf.write(OUT / f"{name}.wav", full, SR)
    words = sum(len(x["text"].split()) for x in times)
    (OUT / f"{name}.json").write_text(json.dumps({"engine": engine, "voice": voice, "seconds": round(len(full) / SR, 2),
                                                 "wpm": round(words / (len(full) / SR) * 60), "made_in_s": round(time.time() - t0),
                                                 "lines": times}, ensure_ascii=False, indent=1))
    print(name, round(len(full) / SR, 1), "s, made in", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
