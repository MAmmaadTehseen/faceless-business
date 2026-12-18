"""lab/voice_bench/bench.py: CPU speed and sound check of free human-sounding voice and song models (2026-12-17).

Samples only: nothing is posted, no database, no Claude. Each engine runs in its own venv (torch pins differ):
  chatterbox  python bench.py chatterbox --out out/vb       Chatterbox (MIT) + Chatterbox Turbo if present, designed refs
  qwen        python bench.py qwen --out out/vb             Qwen3-TTS 0.6B Base clone + 1.7B VoiceDesign direct (Apache 2.0)
  acestep     python bench.py acestep --out out/vb --repo /tmp/ace   ACE-Step 1.5 turbo (MIT), DiT only and with the 0.6B LM
  check       python bench.py check --out out/vb            faster-whisper transcript + word times of every WAV
Every engine writes <engine>/timing.json: seconds of audio, seconds of compute, real-time factor.
"""
from __future__ import annotations

import argparse
import json
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
VOICES = LAB / "assets/voices"
CFG = json.loads((HERE / "texts.json").read_text())
DESIGN = json.loads((VOICES / "channels.json").read_text())["channels"]


def _save(path: Path, wav, sr: int) -> float:
    import numpy as np
    import soundfile as sf
    a = wav.detach().cpu().numpy() if hasattr(wav, "detach") else np.asarray(wav)
    a = a.reshape(-1).astype("float32")
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, a, sr)
    return len(a) / sr


def _record(out: Path, rows: list[dict]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "timing.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    for r in rows:
        print(json.dumps(r, ensure_ascii=False), flush=True)


def chatterbox(out: Path) -> None:
    import torch
    torch.set_num_threads(max(1, torch.get_num_threads()))
    rows = []
    engines = []
    try:
        from chatterbox.tts import ChatterboxTTS
        t = time.time()
        engines.append(("chatterbox", ChatterboxTTS.from_pretrained(device="cpu")))
        rows.append({"engine": "chatterbox", "load_s": round(time.time() - t, 1)})
    except Exception as e:  # noqa: BLE001
        rows.append({"engine": "chatterbox", "error": repr(e), "trace": traceback.format_exc()[-1500:]})
    try:
        from chatterbox.tts_turbo import ChatterboxTurboTTS
        t = time.time()
        engines.append(("turbo", ChatterboxTurboTTS.from_pretrained(device="cpu")))
        rows.append({"engine": "turbo", "load_s": round(time.time() - t, 1)})
    except Exception as e:  # noqa: BLE001
        rows.append({"engine": "turbo", "error": repr(e), "trace": traceback.format_exc()[-1500:]})
    for name, m in engines:
        for ch in CFG["voices"]:
            ref = VOICES / DESIGN[ch]["ref"]
            for ex, cfgw in ((0.5, 0.5), (0.7, 0.35)):
                tag = f"{ch}_ex{ex}_cfg{cfgw}" if name == "chatterbox" else f"{ch}"
                if name == "turbo" and ex != 0.5:
                    continue
                t = time.time()
                try:
                    pieces = []
                    for line in CFG["narration"]:   # one call per sentence, as production would
                        kw = {"audio_prompt_path": str(ref)}
                        if name == "chatterbox":
                            kw.update(exaggeration=ex, cfg_weight=cfgw)
                        torch.manual_seed(7)
                        pieces.append(m.generate(line, **kw).reshape(-1))
                        pieces.append(torch.zeros(int(0.12 * m.sr)))
                    secs = _save(out / name / f"{tag}.wav", torch.cat(pieces), m.sr)
                    took = time.time() - t
                    rows.append({"engine": name, "sample": tag, "audio_s": round(secs, 1), "compute_s": round(took, 1),
                                 "rtf": round(took / secs, 2)})
                except Exception as e:  # noqa: BLE001
                    rows.append({"engine": name, "sample": tag, "error": repr(e), "trace": traceback.format_exc()[-1500:]})
                _record(out / "chatterbox", rows)
    _record(out / "chatterbox", rows)


def qwen(out: Path) -> None:
    import torch
    from qwen_tts import Qwen3TTSModel
    rows = []
    text = " ".join(CFG["narration"])
    try:
        t = time.time()
        m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-0.6B-Base", device_map="cpu", dtype=torch.float32)
        rows.append({"engine": "qwen06_clone", "load_s": round(time.time() - t, 1)})
        for ch in CFG["voices"]:
            ref = VOICES / DESIGN[ch]["ref"]
            ref_text = (VOICES / f"{ch}.txt").read_text().strip()
            t = time.time()
            try:
                torch.manual_seed(7)
                wavs, sr = m.generate_voice_clone(text=text, language="English", ref_audio=str(ref), ref_text=ref_text)
                secs = _save(out / "qwen" / f"clone06_{ch}.wav", wavs[0], sr)
                took = time.time() - t
                rows.append({"engine": "qwen06_clone", "sample": ch, "audio_s": round(secs, 1), "compute_s": round(took, 1), "rtf": round(took / secs, 2)})
            except Exception as e:  # noqa: BLE001
                import inspect
                rows.append({"engine": "qwen06_clone", "sample": ch, "error": repr(e), "trace": traceback.format_exc()[-1500:],
                             "signature": str(inspect.signature(m.generate_voice_clone))})
            _record(out / "qwen", rows)
        del m
    except Exception as e:  # noqa: BLE001
        rows.append({"engine": "qwen06_clone", "error": repr(e), "trace": traceback.format_exc()[-1500:]})
    try:
        t = time.time()
        m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", device_map="cpu", dtype=torch.float32)
        rows.append({"engine": "qwen17_design", "load_s": round(time.time() - t, 1)})
        ch = CFG["voices"][0]
        t = time.time()
        torch.manual_seed(DESIGN[ch].get("seed", 7))
        wavs, sr = m.generate_voice_design(text=[text], language=["English"], instruct=[DESIGN[ch]["design"]])
        secs = _save(out / "qwen" / f"design17_{ch}.wav", wavs[0], sr)
        took = time.time() - t
        rows.append({"engine": "qwen17_design", "sample": ch, "audio_s": round(secs, 1), "compute_s": round(took, 1), "rtf": round(took / secs, 2)})
    except Exception as e:  # noqa: BLE001
        rows.append({"engine": "qwen17_design", "error": repr(e), "trace": traceback.format_exc()[-1500:]})
    _record(out / "qwen", rows)


def acestep(out: Path, repo: Path) -> None:
    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationConfig, GenerationParams, generate_music
    from acestep.llm_inference import LLMHandler
    rows = []
    song = CFG["song"]
    dit = AceStepHandler()
    t = time.time()
    status = dit.initialize_service(project_root=str(repo), config_path="acestep-v15-turbo", device="cpu")
    rows.append({"engine": "acestep", "stage": "dit_load", "load_s": round(time.time() - t, 1), "status": str(status)[:300]})
    _record(out / "acestep", rows)
    llm = LLMHandler()
    modes = [("dit", None)]
    try:
        t = time.time()
        st = llm.initialize(checkpoint_dir=str(repo / "checkpoints"), lm_model_path="acestep-5Hz-lm-0.6B", backend="pt", device="cpu")
        rows.append({"engine": "acestep", "stage": "lm_load", "load_s": round(time.time() - t, 1), "status": str(st)[:300],
                     "ok": bool(getattr(llm, "llm_initialized", False))})
        if getattr(llm, "llm_initialized", False):
            modes.append(("lm", llm))
    except Exception as e:  # noqa: BLE001
        rows.append({"engine": "acestep", "stage": "lm_load", "error": repr(e), "trace": traceback.format_exc()[-1500:]})
    _record(out / "acestep", rows)
    for mode, lm in modes:
        for vname, v in song["variants"].items():
            for seed in (11, 23):
                tag = f"{mode}_{vname}_s{seed}"
                t = time.time()
                try:
                    params = GenerationParams(caption=song["caption"], lyrics=v["lyrics"], bpm=song["bpm"], duration=song["duration"],
                                              vocal_language=v["vocal_language"], inference_steps=8, shift=3.0, seed=seed,
                                              thinking=lm is not None)
                    cfg = GenerationConfig(batch_size=1, use_random_seed=False, seeds=[seed], audio_format="wav")
                    d = out / "acestep" / tag
                    res = generate_music(dit, lm or llm, params, cfg, save_dir=str(d))
                    took = time.time() - t
                    if res.success:
                        p = Path(res.audios[0]["path"])
                        target = out / "acestep" / f"{tag}{p.suffix}"
                        p.replace(target)
                        rows.append({"engine": "acestep", "sample": tag, "audio_s": song["duration"], "compute_s": round(took, 1),
                                     "rtf": round(took / song["duration"], 2), "file": target.name})
                    else:
                        rows.append({"engine": "acestep", "sample": tag, "error": str(res.error)[:1500], "compute_s": round(took, 1)})
                except Exception as e:  # noqa: BLE001
                    rows.append({"engine": "acestep", "sample": tag, "error": repr(e), "trace": traceback.format_exc()[-2000:]})
                _record(out / "acestep", rows)
                if time.time() - t > 900:   # one sample took over 15 min: CPU is too slow, stop here
                    rows.append({"engine": "acestep", "note": "stopped: one sample took > 15 min on CPU"})
                    _record(out / "acestep", rows)
                    return


def check(out: Path) -> None:
    from faster_whisper import WhisperModel
    asr = WhisperModel("small", device="cpu", compute_type="int8")
    report = {}
    for wav in sorted(list(out.rglob("*.wav")) + list(out.rglob("*.flac")) + list(out.rglob("*.mp3"))):
        lang = "en" if "acestep" not in wav.parts else None
        segs, info = asr.transcribe(str(wav), language=lang, word_timestamps=True, beam_size=5)
        words = [{"w": w.word.strip(), "s": round(w.start, 2), "e": round(w.end, 2), "p": round(w.probability, 2)}
                 for s in segs for w in (s.words or [])]
        report[str(wav.relative_to(out))] = {"lang": info.language, "text": " ".join(w["w"] for w in words),
                                             "first_word_s": words[0]["s"] if words else None, "words": words}
        print(wav.name, info.language, "|", report[str(wav.relative_to(out))]["text"][:300], flush=True)
    (out / "transcripts.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("engine", choices=["chatterbox", "qwen", "acestep", "check"])
    ap.add_argument("--out", type=Path, default=Path("out/vb"))
    ap.add_argument("--repo", type=Path, default=Path("/tmp/ace"))
    a = ap.parse_args()
    if a.engine == "acestep":
        acestep(a.out, a.repo)
    else:
        globals()[a.engine](a.out)
