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


def _sentences(text: str) -> list[str]:
    return [x for x in text.split("\n") if x.strip()]


def _join(parts: list, sr: int, gap: float = 0.12) -> np.ndarray:
    out = []
    for a in parts:
        out += [np.asarray(a, dtype=np.float32).reshape(-1), np.zeros(int(gap * sr), np.float32)]
    return np.concatenate(out)


def pocket(text: str, out: Path) -> None:
    """Kyutai Pocket TTS (code MIT; each preset voice has its own licence, listed in the repo's voice page)."""
    from pocket_tts import TTSModel
    lic = hf_license("kyutai/pocket-tts")
    m = TTSModel.load_model()
    for voice in ("michael", "george", "paul", "alba", "eve"):
        t0 = time.time()
        st = m.get_state_for_audio_prompt(voice)
        a = _join([m.generate_audio(st, s).numpy() for s in _sentences(text)], m.sample_rate)
        save(out, f"pocket-{voice}", a, m.sample_rate, {"engine": "Pocket TTS (Kyutai)", "voice": voice,
             "licence": f"weights: {lic}; voice-specific licence: see kyutai pocket-tts voices page",
             "rtf": round((time.time() - t0) / (len(a) / m.sample_rate), 2)})


def qwen3(text: str, out: Path) -> None:
    """Qwen3-TTS CustomVoice preset speakers on CPU (Apache 2.0)."""
    import torch
    from qwen_tts import Qwen3TTSModel
    for size in ("0.6B", "1.7B"):
        repo = f"Qwen/Qwen3-TTS-12Hz-{size}-CustomVoice"
        lic = hf_license(repo)
        m = Qwen3TTSModel.from_pretrained(repo, device_map="cpu", dtype=torch.float32)
        for spk in ("Ryan", "Aiden"):
            t0 = time.time()
            parts, sr = [], 24000
            for s in _sentences(text):
                wavs, sr = m.generate_custom_voice(text=s, language="English", speaker=spk)
                parts.append(wavs[0])
            a = _join(parts, sr)
            save(out, f"qwen3-{size}-{spk.lower()}", a, sr, {"engine": f"Qwen3-TTS {size} CustomVoice", "voice": spk,
                 "licence": lic, "rtf": round((time.time() - t0) / (len(a) / sr), 2)})
        del m


def neutts(text: str, out: Path) -> None:
    """NeuTTS Air (Apache 2.0 weights) with the repo's sample reference voices; output carries a Perth watermark."""
    import subprocess as sp
    from neutts import NeuTTS
    repo = Path("/tmp/neutts-src")
    if not repo.exists():
        sp.run(["git", "clone", "--depth", "1", "https://github.com/neuphonic/neutts", str(repo)], check=True)
    lic = hf_license("neuphonic/neutts-air")
    tts = NeuTTS(backbone_repo="neuphonic/neutts-air", backbone_device="cpu", codec_repo="neuphonic/neucodec", codec_device="cpu")
    for ref in ("dave", "jo"):
        wav_ref, txt_ref = repo / f"samples/{ref}.wav", repo / f"samples/{ref}.txt"
        if not wav_ref.exists() or not txt_ref.exists():
            print(f"neutts: sample {ref} missing", flush=True)
            continue
        codes = tts.encode_reference(str(wav_ref))
        rt = txt_ref.read_text().strip()
        t0 = time.time()
        a = _join([tts.infer(s, codes, rt) for s in _sentences(text)], 24000)
        save(out, f"neutts-air-{ref}", a, 24000, {"engine": "NeuTTS Air (Neuphonic)", "voice": f"sample {ref}",
             "licence": lic, "rtf": round((time.time() - t0) / (len(a) / 24000), 2)})


def chirp(text: str, out: Path) -> None:
    """Google Cloud Chirp 3 HD (paid API inside the 1M characters/month free allowance; key from env GOOGLE_TTS_KEY)."""
    import base64
    import io
    import os
    key = os.environ["GOOGLE_TTS_KEY"]
    url = "https://texttospeech.googleapis.com/v1/text:synthesize?key=" + key
    for name in ("en-US-Chirp3-HD-Charon", "en-US-Chirp3-HD-Fenrir", "en-US-Chirp3-HD-Orus", "en-US-Chirp3-HD-Iapetus",
                 "en-US-Chirp3-HD-Puck", "en-US-Chirp3-HD-Aoede", "en-US-Chirp3-HD-Kore", "en-US-Chirp3-HD-Leda",
                 "en-GB-Chirp3-HD-Charon", "en-GB-Chirp3-HD-Aoede"):
        body = json.dumps({"input": {"text": " ".join(_sentences(text))},
                           "voice": {"languageCode": name[:5], "name": name},
                           "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": 24000}}).encode()
        t0 = time.time()
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            wav = base64.b64decode(json.loads(r.read())["audioContent"])
        a, sr = sf.read(io.BytesIO(wav), dtype="float32")
        save(out, "chirp3-" + name.split("-")[0] + "-" + name.split("-")[-1].lower(), a, sr,
             {"engine": "Google Cloud TTS Chirp 3 HD", "voice": name, "licence": "Google Cloud ToS (commercial use OK, paid API)",
              "rtf": round((time.time() - t0) / (len(a) / sr), 2)})


def gemini(text: str, out: Path) -> None:
    """Gemini TTS on the FREE tier (key from a Google project with no billing: it cannot charge). Delivery is
    directed with Google's audio-profile / director's-notes / transcript prompt format."""
    import base64
    import os
    key = os.environ["GEMINI_API_KEY"]
    prompt = ("# AUDIO PROFILE: A documentary narrator in his thirties, telling a friend an amazing true story.\n"
              "## THE SCENE: A quiet studio. He is genuinely fascinated by space history and it shows.\n"
              "### DIRECTOR'S NOTES\nStyle: warm, curious, conversational, a little excited; never an announcer. "
              "Real breaths between sentences.\nPacing: brisk but unhurried; a short beat of suspense before each big "
              "number; slight smile on the last line.\n### TRANSCRIPT\n" + "\n".join(_sentences(text)))
    for model, voice in [("gemini-3.8-flash-tts", "Charon"), ("gemini-3.8-flash-tts", "Puck"),
                         ("gemini-3.8-flash-tts", "Fenrir"), ("gemini-3.8-flash-tts", "Kore")]:
        body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseModalities": ["AUDIO"],
                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
        t0 = time.time()
        req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                                     data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=180) as r:
            pcm = base64.b64decode(json.loads(r.read())["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
        a = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0
        save(out, f"gemini-{voice.lower()}", a, 24000, {"engine": f"Gemini TTS ({model}), free tier, directed",
             "voice": voice, "licence": "Gemini API terms (free tier)", "rtf": round((time.time() - t0) / (len(a) / 24000), 2)})
        time.sleep(8)   # free-tier rate limit


SPOKEN = {"Saturn V": "Saturn Five", "Kepler-452b": "Kepler four-fifty-two b", "Kepler-452": "Kepler four-fifty-two"}
DESIGNS = {   # round 4: our own voices, designed from a description (no real person is copied)
    "narrator": "A warm male documentary narrator in his thirties with a clear mid-low voice, curious and slightly "
                "excited, conversational and natural, like telling a friend an amazing true story; not an announcer.",
    "host": "An energetic female science presenter in her late twenties, bright and friendly, smiling while she "
            "speaks, crisp articulation, natural rhythm with small pauses before surprising numbers.",
    "storyteller": "A deep, calm male storyteller in his forties, rich and resonant, unhurried, intimate and "
                   "cinematic, a hint of wonder, natural breaths.",
}
DELIVERY = "Warm, curious documentary narration; conversational, a little excited, short pause before each big number."


def spoken(text: str) -> str:
    for k, v in SPOKEN.items():
        text = text.replace(k, v)
    return text


def qwen_design(text: str, out: Path) -> None:
    """Qwen3-TTS VoiceDesign (Apache 2.0): a unique voice per description; also writes a 10 s reference clip per
    design for the clone-based engines (Chatterbox Turbo, LuxTTS), and CustomVoice with delivery instructions."""
    import torch
    from qwen_tts import Qwen3TTSModel
    text = spoken(text)
    sents = _sentences(text)
    repo = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
    lic = hf_license(repo)
    m = Qwen3TTSModel.from_pretrained(repo, device_map="cpu", dtype=torch.float32)
    refs = out / "refs"
    refs.mkdir(parents=True, exist_ok=True)
    for name, desc in DESIGNS.items():
        t0 = time.time()
        wavs, sr = m.generate_voice_design(text=sents, language=["English"] * len(sents), instruct=[desc] * len(sents))
        a = _join(list(wavs), sr)
        save(out, f"design-{name}", a, sr, {"engine": "Qwen3-TTS 1.7B VoiceDesign", "voice": desc[:80], "licence": lic,
                                            "rtf": round((time.time() - t0) / (len(a) / sr), 2)})
        # reference: the first ~10 s (whole sentences) for the clone engines; reference text saved alongside
        ref, txt, acc = [], [], 0.0
        for w, s in zip(wavs, sents):
            ref.append(np.asarray(w, np.float32).reshape(-1)); txt.append(s); acc += len(ref[-1]) / sr
            if acc >= 9:
                break
        sf.write(refs / f"{name}.wav", _join(ref, sr, 0.15), sr)
        (refs / f"{name}.txt").write_text(" ".join(txt))
    del m
    repo = "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"
    m = Qwen3TTSModel.from_pretrained(repo, device_map="cpu", dtype=torch.float32)
    for spk in ("Ryan", "Aiden"):
        t0 = time.time()
        wavs, sr = m.generate_custom_voice(text=sents, language=["English"] * len(sents), speaker=[spk] * len(sents),
                                           instruct=[DELIVERY] * len(sents))
        a = _join(list(wavs), sr)
        save(out, f"customvoice-{spk.lower()}-directed", a, sr, {"engine": "Qwen3-TTS 1.7B CustomVoice + delivery instruction",
             "voice": spk, "licence": hf_license(repo), "rtf": round((time.time() - t0) / (len(a) / sr), 2)})


def _refs(out: Path) -> list[tuple[str, Path, str]]:
    r = Path("out/refs")
    return [(p.stem, p, (r / f"{p.stem}.txt").read_text()) for p in sorted(r.glob("*.wav"))]


def turbo(text: str, out: Path) -> None:
    """Chatterbox Turbo (MIT) with paralinguistic tags, cloning OUR designed voices (refs from qwen_design)."""
    import torch
    from chatterbox.tts_turbo import ChatterboxTurboTTS
    m = ChatterboxTurboTTS.from_pretrained(device="cpu")
    sents = _sentences(spoken(text))
    sents[-2] = sents[-2] + " [chuckle]" if len(sents) > 2 else sents[-2]
    for name, ref, _ in _refs(out):
        t0 = time.time()
        parts = []
        for s in sents:
            with torch.inference_mode():
                parts.append(m.generate(s, audio_prompt_path=str(ref)).squeeze(0).numpy())
        a = _join(parts, m.sr)
        save(out, f"turbo-{name}", a, m.sr, {"engine": "Chatterbox Turbo (tags) in our designed voice", "voice": name,
             "licence": hf_license("ResembleAI/chatterbox-turbo"), "rtf": round((time.time() - t0) / (len(a) / m.sr), 2)})


def lux(text: str, out: Path) -> None:
    """LuxTTS (Apache 2.0), 48 kHz, cloning OUR designed voices."""
    import sys as _s
    _s.path.insert(0, "/tmp/LuxTTS")
    from zipvoice.luxvoice import LuxTTS
    m = LuxTTS("YatharthS/LuxTTS", device="cpu", threads=4)
    sents = _sentences(spoken(text))
    for name, ref, _ in _refs(out):
        enc = m.encode_prompt(str(ref), rms=0.01)
        t0 = time.time()
        parts = [np.asarray(m.generate_speech(s, enc, num_steps=4), np.float32).reshape(-1) for s in sents]
        a = _join(parts, 48000)
        save(out, f"lux-{name}", a, 48000, {"engine": "LuxTTS in our designed voice", "voice": name,
             "licence": hf_license("YatharthS/LuxTTS"), "rtf": round((time.time() - t0) / (len(a) / 48000), 2)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True, choices=["kokoro", "chatterbox", "orpheus", "pocket", "qwen3", "neutts", "chirp", "gemini", "qwen_design", "turbo", "lux"])
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    d = json.loads(Path(a.input).read_text())
    text = "\n".join(d["narration"])
    {"kokoro": kokoro, "chatterbox": chatterbox, "orpheus": orpheus, "pocket": pocket, "qwen3": qwen3, "neutts": neutts, "chirp": chirp, "gemini": gemini, "qwen_design": qwen_design, "turbo": turbo, "lux": lux}[a.engine](text, Path(a.out))


if __name__ == "__main__":
    main()
