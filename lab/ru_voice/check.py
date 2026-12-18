"""Russian voice check (samples only, nothing posted): are the words viewers reported really mispronounced, and which
free voice or setting says them right?  python check.py synth|judge --out DIR [--engine piper|qwen]"""
import argparse, json, re, shutil, subprocess, sys, time
from pathlib import Path
import numpy as np, soundfile as sf
REPORTED = ["бабочка", "змея", "снег", "ложка", "чашка", "рыба", "мёд"]
CONTROL = ["медведь", "молоко", "вода", "хлеб", "яблоко", "собака", "холодно", "быстро", "белый"]
WORDS = REPORTED + CONTROL
SR = 24000


def save(p, a, sr):
    p.parent.mkdir(parents=True, exist_ok=True); sf.write(p, np.asarray(a, np.float32).reshape(-1), sr)


def shift(src, dst, st):  # the duo engine's character shift (lab/duo/build.py)
    r = 2 ** (st / 12)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-af", f"aresample={SR},asetrate={int(SR * r)},aresample={SR},atempo={1 / r:.5f}", "-ar", str(SR), dst], check=True)


def piper(out):
    from piper import PiperVoice, SynthesisConfig
    from piper.download_voices import download_voice
    d = Path("/tmp/piper"); d.mkdir(exist_ok=True)
    for name in ("denis", "dmitri"):
        v = f"ru_RU-{name}-medium"; download_voice(v, d); m = PiperVoice.load(d / f"{v}.onnx")
        for w in WORDS:
            print(name, w, m.phonemize(w), flush=True)
            for tag, text, ls in (("ls1.1", w, 1.1), ("ls1.4", w, 1.4), ("dot1.3", w.capitalize() + ".", 1.3)):
                for take in range(3):  # Piper is random: three takes show how often it fails
                    a = np.concatenate([np.frombuffer(c.audio_int16_bytes, np.int16) for c in m.synthesize(text, syn_config=SynthesisConfig(length_scale=ls))]) / 32768
                    save(out / f"{name}-{tag}" / f"{w}_{take}.wav", a, m.config.sample_rate)
            if name == "denis":
                for st, tag in ((-4.5, "duoB"), (4, "duoA")):
                    for take in range(3):
                        p = out / f"denis-{tag}" / f"{w}_{take}.wav"; p.parent.mkdir(parents=True, exist_ok=True)
                        shift(out / "denis-ls1.1" / f"{w}_{take}.wav", p, st)


def qwen(out):
    import torch
    from qwen_tts import Qwen3TTSModel
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", device_map="cpu", dtype=torch.float32)
    look = {"qwen-m": "Native Russian man, about 40, warm clear teacher, standard Moscow accent, speaks slowly and distinctly.",
            "qwen-f": "Native Russian woman, about 30, friendly clear teacher, standard Moscow accent, speaks slowly and distinctly."}
    for tag, ins in look.items():
        for w in WORDS:
            for take in range(2):
                torch.manual_seed(11 + take); t = time.time()
                a, sr = m.generate_voice_design(text=w.capitalize() + ".", language="Russian", instruct=ins, max_new_tokens=200)
                save(out / tag / f"{w}_{take}.wav", a[0], sr); print(tag, w, take, round(len(a[0]) / sr, 2), "s audio", round(time.time() - t), "s", flush=True)


def kit(out):
    """The production path (lab/kit/voice_ru.py): designed references, then cloned words, each listened to."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1])); from kit import voice_ru as V
    for r in ("ru_f", "ru_m"):
        if not (V.VOICES / f"{r}.wav").exists():
            V.VOICES.mkdir(parents=True, exist_ok=True); print("REF", r, V._ask({"text": V.REF_TEXT, "design": r, "wav": str(V.VOICES / f"{r}.wav")}), flush=True)
            (V.VOICES / f"{r}.txt").write_text(V.REF_TEXT)
        (out / "refs").mkdir(parents=True, exist_ok=True); shutil.copy(V.VOICES / f"{r}.wav", out / "refs" / f"{r}.ref"); shutil.copy(V.VOICES / f"{r}.txt", out / "refs")
        for w in WORDS + ["танцуй", "паук", "ключ", "сыр", "чай", "луна"]:
            d = out / f"kit-{r}"; d.mkdir(parents=True, exist_ok=True); t = time.time()
            try: V.say(w, {"ref": r}, d / f"{w}_0.wav")
            except V.MisheardWord as e: print("GIVEUP", r, e, flush=True); (d / f"{w}_0.wav").unlink(missing_ok=True)
            print("TIME", r, w, round(time.time() - t), flush=True)


def norm(s):
    return re.sub(r"[^а-я]", "", s.lower().replace("ё", "е"))


def cer(a, b):
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        q = [i]
        for j, y in enumerate(b, 1):
            q.append(min(p[j] + 1, q[-1] + 1, p[j - 1] + (x != y)))
        p = q
    return p[-1] / max(1, len(a))


def judge(out):
    """Two independent ears: Whisper large-v3 (knows words) and a Russian letter-level CTC model (writes the raw sounds)."""
    import librosa, torch
    from faster_whisper import WhisperModel
    from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor
    wm = WhisperModel("large-v3", device="cpu", compute_type="int8")
    n = "jonatasgrosman/wav2vec2-large-xlsr-53-russian"; pr = Wav2Vec2Processor.from_pretrained(n); cm = Wav2Vec2ForCTC.from_pretrained(n).eval()
    rows = []
    for p in sorted(out.rglob("*.wav")):
        w = p.stem.rsplit("_", 1)[0]
        a, _ = librosa.load(p, sr=16000); pad = np.zeros(8000, np.float32); a = np.concatenate([pad, a, pad])
        h = " ".join(s.text for s in wm.transcribe(a, language="ru", beam_size=5, condition_on_previous_text=False)[0]).strip()
        with torch.no_grad():
            c = pr.batch_decode(cm(pr(a, sampling_rate=16000, return_tensors="pt").input_values).logits.argmax(-1))[0]
        rows.append({"voice": p.parent.name, "word": w, "whisper": h, "letters": c, "w_cer": round(cer(norm(w), norm(h)), 2), "l_cer": round(cer(norm(w), norm(c)), 2)})
    (out / "heard.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    for v in sorted({r["voice"] for r in rows}):
        for kind, ws in (("reported", REPORTED), ("control", CONTROL)):
            R = [r for r in rows if r["voice"] == v and r["word"] in ws]
            print(f"SUM {v:14} {kind:8} n={len(R)} whisper_exact={sum(r['w_cer'] == 0 for r in R)} mean_w={np.mean([r['w_cer'] for r in R]):.2f} letters_exact={sum(r['l_cer'] == 0 for r in R)} mean_l={np.mean([r['l_cer'] for r in R]):.2f}")
    for r in rows:
        if r["w_cer"] or r["l_cer"]:
            print("MISS", r["voice"], r["word"], "| whisper:", r["whisper"], "| letters:", r["letters"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("--engine", default="piper"); ap.add_argument("--out", type=Path, default=Path("out/ru"))
    a = ap.parse_args(); judge(a.out) if a.cmd == "judge" else {"piper": piper, "qwen": qwen, "kit": kit}[a.engine](a.out)
