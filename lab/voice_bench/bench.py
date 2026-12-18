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
import re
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


def _lm(repo: Path, name: str):
    from acestep.llm_inference import LLMHandler
    from huggingface_hub import snapshot_download
    d = repo / "checkpoints" / name
    if not d.exists():
        snapshot_download(f"ACE-Step/{name}", local_dir=str(d))
    llm = LLMHandler()
    st = llm.initialize(checkpoint_dir=str(repo / "checkpoints"), lm_model_path=name, backend="pt", device="cpu")
    return llm, str(st)[:300]


def acestep(out: Path, repo: Path) -> None:
    """Round 2: the production guess3 format. dit = lyrics straight into the DiT; lm06/lm17 = the 5 Hz LM plans the
    song first (better structure, slower); cover = re-sing the existing chant (keeps its timing, so the beat grid holds)."""
    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationConfig, GenerationParams, generate_music
    from acestep.llm_inference import LLMHandler
    import os
    rows = []
    song = CFG["song"]
    mode0 = (os.environ.get("SONG_MODES", "").split() or ["dit"])[0]
    MODEL = "acestep-v15-sft" if mode0 == "sft" else "acestep-v15-turbo"
    dit = AceStepHandler()
    t = time.time()
    status = dit.initialize_service(project_root=str(repo), config_path=MODEL, device="cpu")
    rows.append({"engine": "acestep", "stage": "dit_load", "load_s": round(time.time() - t, 1), "status": str(status)[:200]})
    _record(out / "acestep", rows)
    none = LLMHandler()
    for mode in (os.environ.get("SONG_MODES", "").split() or song["modes"]):
        lm = None
        if mode.startswith("lm"):
            name = {"lm06": "acestep-5Hz-lm-0.6B", "lm17": "acestep-5Hz-lm-1.7B"}[mode]
            try:
                t = time.time()
                lm, st = _lm(repo, name)
                rows.append({"engine": "acestep", "stage": f"{mode}_load", "load_s": round(time.time() - t, 1), "status": st,
                             "ok": bool(getattr(lm, "llm_initialized", False))})
                if not getattr(lm, "llm_initialized", False):
                    continue
            except Exception as e:  # noqa: BLE001
                rows.append({"engine": "acestep", "stage": f"{mode}_load", "error": repr(e), "trace": traceback.format_exc()[-1500:]})
                _record(out / "acestep", rows)
                continue
        variants = {k: v for k, v in song["variants"].items() if k in (os.environ.get("SONG_VARIANTS", "").split() or song["variants"])}
        seeds = [int(x) for x in os.environ.get("SONG_SEEDS", "").split()] or song["seeds"]
        for vname, v in variants.items():
            for seed in seeds:
                tag = f"{mode}_{vname}_s{seed}"
                t = time.time()
                try:
                    kw = dict(caption=v.get("caption", song.get("caption")), lyrics=v["lyrics"], bpm=song["bpm"], duration=song["duration"],
                              vocal_language=v["vocal_language"], inference_steps=8, shift=3.0, seed=seed,
                              thinking=lm is not None, use_cot_language=False, use_cot_caption=False)
                    if mode == "sft":   # 50 steps with guidance: slower, follows the lyrics better (ACE-Step tutorial)
                        kw.update(inference_steps=50, guidance_scale=7.0, shift=1.0)
                    if mode == "cover":
                        kw.update(task_type="cover", src_audio=str(HERE / song["cover_src"]), audio_cover_strength=0.5)
                    params = GenerationParams(**kw)
                    cfg = GenerationConfig(batch_size=1, use_random_seed=False, seeds=[seed], audio_format="wav")
                    res = generate_music(dit, lm or none, params, cfg, save_dir=str(out / "acestep" / tag))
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
        if lm is not None:
            del lm
    _record(out / "acestep", rows)


def _cer(a: str, b: str) -> float:
    import difflib
    from anyascii import anyascii
    a, b = (re.sub(r"[^a-z]", "", anyascii(x).lower()) for x in (a, b))
    if not a:
        return 1.0
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    same = sum(blk.size for blk in sm.get_matching_blocks())
    return round(1 - 2 * same / (len(a) + len(b)), 3) if b else 1.0


def songcheck(out: Path, asr) -> dict:
    """Each expected word: where is it sung (first pass, any language), and does a recogniser for ITS language hear it
    (clip around it, transcribed with language=<code>)? CER <= 0.35 against the native or romanised spelling passes."""
    import numpy as np
    import soundfile as sf
    report = {}
    for wav in sorted((out / "acestep").glob("*.wav")):
        vname = wav.stem.split("_", 1)[1].rsplit("_s", 1)[0]
        words = CFG["song"]["variants"][vname]["words"]
        a, sr = sf.read(wav, dtype="float32")
        a = a.mean(axis=1) if a.ndim > 1 else a
        if sr != 16000:
            import scipy.signal as ss
            a = ss.resample_poly(a, 16000, sr).astype(np.float32)
        segs, info = asr.transcribe(a, word_timestamps=True, beam_size=5)
        hw = [w for s in segs for w in (s.words or [])]
        found = []
        for ex in words:
            best = min(hw, key=lambda w: min(_cer(ex["native"], w.word), _cer(ex["roman"], w.word)), default=None)
            if best is None:
                found.append({"code": ex["code"], "pass": False, "why": "nothing heard"})
                continue
            s0, s1 = max(0, int((best.start - 0.25) * 16000)), int((best.end + 0.25) * 16000)
            sg, _ = asr.transcribe(a[s0:s1], language=ex["code"], beam_size=5)
            heard = " ".join(x.text.strip() for x in sg)
            c = min(min(_cer(ex["native"], x), _cer(ex["roman"], x)) for x in [heard, *heard.split()])
            found.append({"code": ex["code"], "at": round(best.start, 2), "first_pass": best.word.strip(), "heard": heard,
                          "cer": c, "pass": c <= 0.35})
        report[wav.name] = {"lang": info.language, "text": " ".join(w.word.strip() for w in hw),
                            "first_word_s": round(hw[0].start, 2) if hw else None, "words": found,
                            "all_pass": all(f["pass"] for f in found)}
        print(wav.name, "PASS" if report[wav.name]["all_pass"] else "fail", [(f["code"], f.get("heard"), f.get("cer")) for f in found], flush=True)
    return report


def check(out: Path) -> None:
    from faster_whisper import WhisperModel
    asr = WhisperModel("small", device="cpu", compute_type="int8")
    report = {}
    for wav in sorted(list(out.rglob("*.wav")) + list(out.rglob("*.flac")) + list(out.rglob("*.mp3"))):
        if "acestep" in wav.parts:
            continue   # songs: songcheck() below
        lang = "en"
        segs, info = asr.transcribe(str(wav), language=lang, word_timestamps=True, beam_size=5)
        words = [{"w": w.word.strip(), "s": round(w.start, 2), "e": round(w.end, 2), "p": round(w.probability, 2)}
                 for s in segs for w in (s.words or [])]
        report[str(wav.relative_to(out))] = {"lang": info.language, "text": " ".join(w["w"] for w in words),
                                             "first_word_s": words[0]["s"] if words else None, "words": words}
        print(wav.name, info.language, "|", report[str(wav.relative_to(out))]["text"][:300], flush=True)
    (out / "transcripts.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))
    if (out / "acestep").exists():
        (out / "songcheck.json").write_text(json.dumps(songcheck(out, asr), indent=1, ensure_ascii=False))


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
